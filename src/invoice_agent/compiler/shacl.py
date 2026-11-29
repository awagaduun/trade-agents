"""実効ルール → SHACL-SPARQL シェイプ（Turtle）への変換。

出力は決定的（同じ入力なら同じバイト列）にする。generated/ の差分チェックで使うため。
"""

from __future__ import annotations

import itertools
import json
from typing import Any

from rdflib import RDF, RDFS, SH, Graph, Literal, URIRef
from rdflib.namespace import XSD

from .. import config
from .loader import CompiledRuleSet, EffectiveRule, Guideline
from .paths import FieldPath, parse_path, supplier_index

PREFIXES = f"""PREFIX trade: <{config.TRADE}>
PREFIX charge: <{config.CHARGE}>
PREFIX party: <{config.PARTY}>
PREFIX xsd: <{XSD}>
"""

_OPS = {"eq": "=", "ne": "!=", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}


class _Vars:
    """クエリ内で衝突しない変数名を払い出す。"""

    def __init__(self) -> None:
        self._n = itertools.count()

    def new(self, hint: str) -> str:
        return f"?_{hint}{next(self._n)}"


def _lit(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(float(v)) if isinstance(v, float) else str(v)
    return json.dumps(str(v), ensure_ascii=False)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def bind_path(fp: FieldPath, var: str, vs: _Vars, roots: dict[str, str]) -> list[str]:
    """パスの値を var に束縛する三つ組パターン。roots は root → 書類の変数（同じクエリ内で共有）。"""
    lines: list[str] = []
    if fp.root == config.TARGET_ROOT:
        doc = "$this"
    else:
        link = config.ROOTS[fp.root][1]
        if fp.root not in roots:
            roots[fp.root] = vs.new(fp.root)
            lines.append(f"$this trade:{link} {roots[fp.root]} .")
        doc = roots[fp.root]
    if fp.is_document:
        lines.append(f"BIND({doc} AS {var})")
        return lines
    if fp.concept:
        node = vs.new("n")
        lines.append(f"{doc} trade:{fp.slot} {node} .")
        lines.append(f"{node} trade:charge_type charge:{fp.concept} ; trade:{fp.sub} {var} .")
    else:
        lines.append(f"{doc} trade:{fp.slot} {var} .")
    return lines


def scope_pattern(scope: dict[str, Any], vs: _Vars) -> list[str]:
    lines: list[str] = []
    sup = scope.get("supplier")
    if sup:
        sups = sup if isinstance(sup, list) else [sup]
        iris = ", ".join(f"party:{supplier_index()[s]}" for s in sups)
        v = vs.new("sup")
        # SHACL-SPARQL では VALUES が使えないので FILTER IN で書く
        lines.append(f"$this trade:supplier {v} . FILTER({v} IN ({iris}))")
    if scope.get("product_category"):
        lines.append(f"$this trade:product_category {_lit(scope['product_category'])} .")
    if scope.get("valid_from") or scope.get("valid_to"):
        d = vs.new("date")
        lines.append(f"$this trade:document_date {d} .")
        if scope.get("valid_from"):
            lines.append(f'FILTER({d} >= "{scope["valid_from"]}"^^xsd:date)')
        if scope.get("valid_to"):
            lines.append(f'FILTER({d} <= "{scope["valid_to"]}"^^xsd:date)')
    return lines


def _scope_block(rule_scope: dict[str, Any], excluded: list[dict[str, Any]], vs: _Vars) -> list[str]:
    lines = scope_pattern(rule_scope, vs)
    for ex in excluded:
        inner = scope_pattern(ex, vs)
        if inner:
            lines.append("FILTER NOT EXISTS { " + " ".join(inner) + " }")
    return lines


def _cmp_expr(a: str, op: str, cond: dict[str, Any], b: str | None = None) -> str:
    """条件式。数値は数値として、それ以外は文字列として比べる。"""
    if op in ("in", "not_in"):
        vals = cond.get("values") or []
        inner = ", ".join(_lit(str(x)) for x in vals)
        expr = f"STR({a}) IN ({inner})"
        return expr if op == "in" else f"!({expr})"
    sop = _OPS[op]
    if b is not None:
        return f"STR({a}) {sop} STR({b})" if op in ("eq", "ne") else f"{a} {sop} {b}"
    val = cond.get("value")
    if _is_number(val):
        return f"{a} {sop} {_lit(val)}"
    return f"STR({a}) {sop} {_lit(str(val))}"


def condition_pattern(cond: dict[str, Any], applies_to: str, vs: _Vars, roots: dict[str, str], negate: bool) -> list[str]:
    """条件が成り立つ（negate=True なら成り立たない）ときに解をもつパターン。"""
    fp = parse_path(cond["field"], applies_to)
    op = cond["op"]
    if op in ("exists", "not_exists"):
        holds_when_present = op == "exists"
        v = vs.new("v")
        inner = " ".join(bind_path(fp, v, vs, dict(roots)))
        if holds_when_present != negate:
            return bind_path(fp, v, vs, roots)
        return [f"FILTER NOT EXISTS {{ {inner} }}"]
    v = vs.new("v")
    lines = bind_path(fp, v, vs, roots)
    other = None
    if cond.get("value_from"):
        other = vs.new("w")
        lines += bind_path(parse_path(cond["value_from"], applies_to), other, vs, roots)
    expr = _cmp_expr(v, op, cond, other)
    lines.append(f"FILTER(!({expr}))" if negate else f"FILTER({expr})")
    return lines


_OP_JA = {
    "eq": "=", "ne": "≠", "gt": ">", "gte": "≥", "lt": "<", "lte": "≤",
    "in": "∈", "not_in": "∉", "exists": "があること", "not_exists": "がないこと",
}


def _describe(cond: dict[str, Any]) -> str:
    op = cond["op"]
    if op in ("exists", "not_exists"):
        return f"{cond['field']} {_OP_JA[op]}"
    rhs = cond.get("value_from") or cond.get("value")
    if op in ("in", "not_in"):
        rhs = "[" + ", ".join(map(str, cond.get("values") or [])) + "]"
    return f"{cond['field']} {_OP_JA[op]} {rhs}"


def _compare_query(rule: EffectiveRule, vs: _Vars, roots: dict[str, str]) -> list[str]:
    c = rule.check
    a, b = vs.new("a"), vs.new("b")
    lines = bind_path(parse_path(c["compare"], rule.applies_to), a, vs, roots)
    lines += bind_path(parse_path(c["with"], rule.applies_to), b, vs, roots)
    direction = c.get("direction") or "both"
    diff = {"both": f"ABS({a} - {b})", "over": f"({a} - {b})", "under": f"({b} - {a})"}[direction]
    parts = []
    if c.get("tolerance_pct") is not None:
        parts.append(f"(ABS({b}) * {float(c['tolerance_pct'])} / 100)")
    if c.get("tolerance_abs") is not None:
        parts.append(f"{float(c['tolerance_abs'])}")
    tol = "0" if not parts else parts[0] if len(parts) == 1 else f"IF({parts[0]} > {parts[1]}, {parts[0]}, {parts[1]})"
    lines += [
        f"BIND({diff} AS ?diff)",
        f"BIND({tol} AS ?tol)",
        "FILTER(?diff > ?tol)",
        f'BIND(CONCAT("{c["compare"]}=", STR({a}), " / {c["with"]}=", STR({b}), " / 差=", STR(?diff), " / 許容=", STR(?tol)) AS ?value)',
    ]
    return lines


def _required_query(rule: EffectiveRule, vs: _Vars, roots: dict[str, str]) -> list[str]:
    blocks = []
    for p in rule.check["required"]:
        fp = parse_path(p, rule.applies_to)
        v = vs.new("v")
        inner = " ".join(bind_path(fp, v, vs, {}))
        blocks.append(f'{{ FILTER NOT EXISTS {{ {inner} }} BIND("{p}" AS ?value) }}')
    return [" UNION ".join(blocks)]


def _derive_query(rule: EffectiveRule, vs: _Vars, roots: dict[str, str], when: list, then: dict | None) -> list[str]:
    lines: list[str] = []
    for cond in when:
        lines += condition_pattern(cond, rule.applies_to, vs, roots, negate=False)
    if then is not None:
        lines += condition_pattern(then, rule.applies_to, vs, roots, negate=True)
        lines.append(f'BIND("満たすべき条件: {_describe(then)}" AS ?value)')
    else:
        lines.append(f'BIND("{when[0]["field"]}" AS ?value)')
    return lines


def _match_count_query(rule: EffectiveRule, vs: _Vars, roots: dict[str, str]) -> list[str]:
    mc = rule.check["match_count"]
    left = parse_path(mc["left"], rule.applies_to)
    right = parse_path(mc["right"], rule.applies_to)
    # 相手の書類が存在するときだけ判定する（書類の有無は required で見る）
    lines: list[str] = []
    for fp in (left, right):
        if fp.root != config.TARGET_ROOT and fp.root not in roots:
            lines += bind_path(FieldPath(raw=fp.root, root=fp.root), vs.new("doc"), vs, roots)

    def one_side(src: FieldPath, dst: FieldPath, label: str) -> str:
        x, y = vs.new("x"), vs.new("y")
        p_src = " ".join(bind_path(src, x, vs, dict(roots)))
        p_dst = " ".join(bind_path(dst, y, vs, dict(roots)))
        return (
            f"{{ {p_src} FILTER NOT EXISTS {{ {p_dst} FILTER(STR({y}) = STR({x})) }} "
            f'BIND(CONCAT("{label}: ", STR({x})) AS ?value) }}'
        )

    lines.append(
        one_side(left, right, f"{mc['left']} にだけある")
        + " UNION "
        + one_side(right, left, f"{mc['right']} にだけある")
    )
    return lines


def rule_query(rule: EffectiveRule) -> str:
    vs = _Vars()
    roots: dict[str, str] = {}
    body = _scope_block(rule.scope, rule.excluded_scopes, vs)
    if rule.kind == "compare":
        body += _compare_query(rule, vs, roots)
    elif rule.kind == "required":
        body += _required_query(rule, vs, roots)
    elif rule.kind == "derive":
        d = rule.check["derive"]
        body += _derive_query(rule, vs, roots, d.get("when") or [], d["then"])
    elif rule.kind == "match_count":
        body += _match_count_query(rule, vs, roots)
    else:  # pragma: no cover - loader で弾く
        raise ValueError(rule.kind)
    inner = "\n    ".join(body)
    return f"{PREFIXES}SELECT $this ?value WHERE {{\n    {inner}\n}}"


def guideline_query(g: Guideline) -> str:
    vs = _Vars()
    roots: dict[str, str] = {}
    dummy = EffectiveRule(
        id=g.id, name=g.name, applies_to=g.applies_to, kind="derive", check={}, scope={},
        on_violation="warn", source=g.source, file=g.file,
    )
    body = _derive_query(dummy, vs, roots, g.when, None)
    inner = "\n    ".join(body)
    return f"{PREFIXES}SELECT $this ?value WHERE {{\n    {inner}\n}}"


def compile_to_shacl(rs: CompiledRuleSet) -> Graph:
    g = Graph()
    g.bind("sh", SH)
    g.bind("trade", config.TRADE)
    g.bind("rule", config.RULE)
    severity = {"hold_for_review": SH.Violation, "warn": SH.Warning}
    for r in rs.rules:
        shape = config.RULE[r.id]
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, RDFS.label, Literal(r.name, lang="ja")))
        g.add((shape, config.TRADE.rule_id, Literal(r.id)))
        g.add((shape, config.TRADE.rule_source, Literal(json.dumps(r.source, ensure_ascii=False, sort_keys=True))))
        g.add((shape, SH.targetClass, config.TRADE[r.applies_to]))
        g.add((shape, SH.severity, severity[r.on_violation]))
        c = URIRef(f"{config.RULE}{r.id}/sparql")
        g.add((shape, SH.sparql, c))
        g.add((c, RDF.type, SH.SPARQLConstraint))
        g.add((c, SH.message, Literal(f"[{r.id}] {r.name}", lang="ja")))
        g.add((c, SH.select, Literal(rule_query(r))))
    for gl in rs.guidelines:
        shape = config.RULE[gl.id]
        g.add((shape, RDF.type, SH.NodeShape))
        g.add((shape, RDFS.label, Literal(gl.name, lang="ja")))
        g.add((shape, config.TRADE.rule_id, Literal(gl.id)))
        g.add((shape, SH.targetClass, config.TRADE[gl.applies_to]))
        g.add((shape, SH.severity, SH.Info))
        c = URIRef(f"{config.RULE}{gl.id}/sparql")
        g.add((shape, SH.sparql, c))
        g.add((c, RDF.type, SH.SPARQLConstraint))
        g.add((c, SH.message, Literal(f"[{gl.id}] {gl.name}", lang="ja")))
        g.add((c, SH.select, Literal(guideline_query(gl))))
    return g
