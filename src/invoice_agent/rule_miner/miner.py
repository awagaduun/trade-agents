"""規程（PDF/テキスト）と会議録（テキスト）からルール候補を抜き出す。

LLM が候補を出し、このモジュールが
・出典（文書名とページ、または会議と発言）を付け
・スキーマに合うか確かめ
・既存ルールと同じ内容なら「重複」として書き出さない
ところまでを決定的に行う。rules/ への反映は人がレビュー画面で承認したときだけ。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .. import config
from ..agent.nodes.extract import read_document
from ..candidates import list_candidates, write_rule_candidate
from ..compiler.loader import CompiledRuleSet, load_ruleset
from ..kg.vocab import load_all
from ..llm import LLM, get_llm

_DOC_RE = re.compile(r"^文書名[:：]\s*(.+)$", re.M)
_MEETING_RE = re.compile(r"^会議[:：]\s*((\d{4}-\d{2}-\d{2}).*)$", re.M)


def source_meta(path: Path, text: str) -> dict[str, Any]:
    m = _MEETING_RE.search(text)
    if m:
        return {"meeting": m.group(1).strip(), "date": m.group(2)}
    d = _DOC_RE.search(text)
    return {"doc": d.group(1).strip() if d else path.name}


def mining_context(rs: CompiledRuleSet | None = None) -> dict[str, Any]:
    rs = rs or load_ruleset()
    vocab = load_all()
    base_rule_for = {
        r.applies_to: r.id for r in rs.rules
        if r.kind == "compare" and not r.overrides
        and r.check.get("compare") == "invoice.total_amount" and r.check.get("with") == "po.total_amount"
    }
    return {
        "rules": {r.id: r.to_index() for r in rs.rules},
        "guidelines": {g.id: g.to_index() for g in rs.guidelines},
        "charge_labels": dict(vocab["charge_type"].labels),
        "supplier_labels": sorted({*vocab["supplier"].pref.values(), *_alt_labels(vocab["supplier"])}),
        "base_rule_for": base_rule_for,
    }


def _alt_labels(v) -> list[str]:  # noqa: ANN001
    # 正規化前の表記は辞書ファイルから取り直す（prefLabel 以外も scope に書けるように）
    from ..compiler.paths import supplier_index

    return list(supplier_index())


def _num(x: Any) -> Any:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else x


def _normalize(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _normalize(v) for k, v in sorted(obj.items()) if v is not None}
    if isinstance(obj, list):
        return [_normalize(v) for v in obj]
    return _num(obj) if not isinstance(obj, str) else obj


def find_duplicate(rule: dict[str, Any], context: dict[str, Any], pending: list[dict[str, Any]]) -> str | None:
    """既存ルール（実効ルール）または未処理の候補と同じ内容なら、その ID を返す。"""
    if rule.get("_type") == "guideline":
        for gid, g in {**context["guidelines"], **{p["id"]: p for p in pending if p["id"].startswith("G-")}}.items():
            if _normalize(g.get("when")) == _normalize(rule.get("when")):
                return gid
        return None
    if rule.get("overrides"):
        base = context["rules"].get(rule["overrides"], {})
        for rid, r in context["rules"].items():
            if r.get("overrides") != rule["overrides"]:
                continue
            merged_scope = {**base.get("scope", {}), **(rule.get("scope") or {})}
            merged_check = {**base.get("check", {}), **(rule.get("check") or {})}
            if _normalize(r["scope"]) == _normalize(merged_scope) and _normalize(r["check"]) == _normalize(merged_check):
                return rid
    else:
        for rid, r in context["rules"].items():
            # 候補に適用範囲がなければ、判定内容が同じ既存ルールを重複とみなす（範囲の差は人が判断する）
            same_scope = not rule.get("scope") or _normalize(r.get("scope") or {}) == _normalize(rule["scope"])
            if (r["applies_to"] == rule.get("applies_to") and not r.get("overrides")
                    and _normalize(r["check"]) == _normalize(rule.get("check")) and same_scope):
                return rid
    for p in pending:
        keys = ("applies_to", "check", "scope", "overrides")
        if all(_normalize(p.get(k)) == _normalize(rule.get(k)) for k in keys):
            return p["id"]
    return None


def mine_file(path: Path, llm: LLM | None = None, *, rules_dir: Path | None = None,
              cand_dir: Path | None = None) -> list[dict[str, Any]]:
    """1ファイルからルール候補を書き出し、各候補の扱い（written / duplicate / invalid）を返す。"""
    llm = llm or get_llm()
    rules_dir = rules_dir or config.RULES_DIR
    cand_dir = cand_dir or config.CANDIDATES_DIR
    text = read_document(path)
    meta = source_meta(path, text)
    context = mining_context(load_ruleset(rules_dir))
    if meta.get("date"):
        context["meeting_date"] = meta["date"]
    pending = [c.data for c in list_candidates(cand_dir) if c.kind != "vocab"]
    report = []
    for item in llm.mine_rules(text, {k: v for k, v in meta.items() if k != "date"}, context):
        rule = dict(item["rule"])
        if meta.get("meeting"):
            src = {"meeting": meta["meeting"], "quote": item["quote"]}
        else:
            src = {"doc": meta["doc"], "page": item.get("page"), "quote": item["quote"]}
            if src["page"] is None:
                src["section"] = "（ページ不明）"
        dup = find_duplicate(rule, context, pending)
        if dup:
            report.append({"status": "duplicate", "of": dup, "quote": item["quote"]})
            continue
        written, errs = write_rule_candidate(
            rule, src, f"{path.name} から抽出（{llm.name}）", rules_dir=rules_dir, cand_dir=cand_dir, origin="mined",
        )
        if written:
            import yaml

            pending.append(yaml.safe_load(written.read_text(encoding="utf-8"))[0])
            report.append({"status": "written", "path": str(written), "quote": item["quote"]})
        else:
            report.append({"status": "invalid", "errors": errs, "quote": item["quote"]})
    return report
