"""ルールYAMLの読み込み・スキーマ検証・上書き（overrides）の解決。"""

from __future__ import annotations

import copy
import datetime as dt
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from linkml.validator import validate

from .. import config
from .paths import PathError, invoice_classes, parse_path, supplier_index

CHECK_KINDS = ("compare", "required", "derive", "match_count")
GUIDELINE_FILE = "guidelines.yaml"


class RuleError(ValueError):
    """ルールYAMLの誤り。メッセージにはルールIDとファイル名を含める。"""


@dataclass
class EffectiveRule:
    id: str
    name: str
    applies_to: str
    kind: str
    check: dict[str, Any]
    scope: dict[str, Any]
    on_violation: str
    source: dict[str, Any]
    file: str
    overrides: str | None = None
    excluded_scopes: list[dict[str, Any]] = field(default_factory=list)

    def to_index(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "applies_to": self.applies_to,
            "kind": self.kind,
            "check": self.check,
            "scope": self.scope,
            "on_violation": self.on_violation,
            "source": self.source,
            "file": self.file,
            "overrides": self.overrides,
            "overridden_by_scopes": self.excluded_scopes,
        }


@dataclass
class Guideline:
    id: str
    name: str
    text: str
    applies_to: str
    when: list[dict[str, Any]]
    source: dict[str, Any]
    file: str

    def to_index(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "text": self.text,
            "applies_to": self.applies_to,
            "when": self.when,
            "source": self.source,
            "file": self.file,
        }


@dataclass
class CompiledRuleSet:
    rules: list[EffectiveRule]
    guidelines: list[Guideline]

    def index(self) -> dict[str, Any]:
        return {
            "rules": {r.id: r.to_index() for r in self.rules},
            "guidelines": {g.id: g.to_index() for g in self.guidelines},
        }


def _jsonable(obj: Any) -> Any:
    """YAML の date を ISO 文字列にそろえる（スキーマ検証と JSON 出力のため）。"""
    return json.loads(json.dumps(obj, default=lambda o: o.isoformat() if isinstance(o, dt.date) else str(o)))


@lru_cache(maxsize=1)
def _schema_path() -> str:
    return str(config.RULE_SCHEMA)


def schema_errors(item: dict[str, Any], target_class: str) -> list[str]:
    report = validate(_jsonable(item), _schema_path(), target_class=target_class)
    return [r.message for r in report.results]


def read_yaml_list(path: Path) -> list[dict[str, Any]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise RuleError(f"{path.name}: ルールファイルはリスト形式で書いてください")
    return data


def _check_source(rid: str, src: dict[str, Any], where: str) -> None:
    if not src.get("quote"):
        raise RuleError(f"{where} {rid}: source.quote（引用）は必須です")
    if not (src.get("doc") or src.get("meeting")):
        raise RuleError(f"{where} {rid}: source には doc（文書名）か meeting（会議）のどちらかが必要です")
    if src.get("doc") and src.get("page") is None and not src.get("section"):
        raise RuleError(f"{where} {rid}: 文書が出典のときは page か section を書いてください")


def _check_scope(rid: str, scope: dict[str, Any], where: str) -> None:
    sup = scope.get("supplier")
    if sup and sup != "*":
        for s in sup if isinstance(sup, list) else [sup]:
            if s not in supplier_index():
                raise RuleError(f"{where} {rid}: scope.supplier {s!r} が vocab/parties.skos.ttl にありません")


def _kind_of(check: dict[str, Any]) -> str:
    kinds = [k for k in CHECK_KINDS if check.get(k) is not None]
    if len(kinds) != 1:
        raise RuleError(f"check には {CHECK_KINDS} のうち1つだけを書いてください（現在: {kinds or 'なし'}）")
    return kinds[0]


def _validate_paths(rule: EffectiveRule, where: str) -> None:
    c = rule.check
    paths: list[str] = []
    if rule.kind == "compare":
        if c.get("with") is None:
            raise RuleError(f"{where} {rule.id}: compare には with が必要です")
        paths += [c["compare"], c["with"]]
    elif rule.kind == "required":
        paths += list(c["required"])
    elif rule.kind == "derive":
        d = c["derive"]
        conds = list(d.get("when") or []) + ([d["then"]] if d.get("then") else [])
        if not d.get("then"):
            raise RuleError(f"{where} {rule.id}: derive には then が必要です")
        for cond in conds:
            paths.append(cond["field"])
            if cond.get("value_from"):
                paths.append(cond["value_from"])
    elif rule.kind == "match_count":
        paths += [c["match_count"]["left"], c["match_count"]["right"]]
    for p in paths:
        try:
            parse_path(p, rule.applies_to)
        except PathError as e:
            raise RuleError(f"{where} {rule.id}: {e}") from e


def deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_guidelines(path: Path) -> list[Guideline]:
    out = []
    for raw in read_yaml_list(path):
        gid = raw.get("id", "?")
        errs = schema_errors(raw, "Guideline")
        if errs:
            raise RuleError(f"{path.name} {gid}: スキーマ違反: {errs}")
        _check_source(gid, raw["source"], path.name)
        applies_to = raw.get("applies_to") or config.TARGET_CLASS
        g = Guideline(
            id=gid,
            name=raw.get("name", gid),
            text=raw["text"],
            applies_to=applies_to,
            when=_jsonable(raw.get("when") or []),
            source=_jsonable(raw["source"]),
            file=path.name,
        )
        probe = EffectiveRule(
            id=gid, name=g.name, applies_to=applies_to, kind="derive",
            check={"derive": {"when": g.when, "then": g.when[0] if g.when else None}},
            scope={}, on_violation="warn", source=g.source, file=path.name,
        )
        if g.when:
            _validate_paths(probe, path.name)
        out.append(g)
    return out


def load_ruleset(rules_dir: Path | None = None) -> CompiledRuleSet:
    """rules/*.yaml を読み、上書きを解決した実効ルールの一覧を返す。"""
    rules_dir = rules_dir or config.RULES_DIR
    raw_rules: dict[str, tuple[dict[str, Any], str]] = {}
    guidelines: list[Guideline] = []
    for path in sorted(rules_dir.glob("*.yaml")):
        if path.name.startswith("_"):
            continue
        if path.name == GUIDELINE_FILE:
            guidelines = load_guidelines(path)
            continue
        for raw in read_yaml_list(path):
            rid = raw.get("id", "?")
            errs = schema_errors(raw, "Rule")
            if errs:
                raise RuleError(f"{path.name} {rid}: スキーマ違反: {errs}")
            if raw.get("status", "active") != "active":
                continue
            if rid in raw_rules:
                raise RuleError(f"{path.name} {rid}: ルールIDが重複しています（{raw_rules[rid][1]}）")
            _check_source(rid, raw["source"], path.name)
            _check_scope(rid, raw.get("scope") or {}, path.name)
            raw_rules[rid] = (_jsonable(raw), path.name)

    inv_classes = invoice_classes()
    effective: dict[str, EffectiveRule] = {}
    # 1) 基本ルール
    for rid, (raw, fname) in raw_rules.items():
        if raw.get("overrides"):
            continue
        for key in ("name", "applies_to", "check", "on_violation"):
            if not raw.get(key):
                raise RuleError(f"{fname} {rid}: {key} は必須です（overrides のないルール）")
        if raw["applies_to"] not in inv_classes:
            raise RuleError(f"{fname} {rid}: applies_to {raw['applies_to']!r} は判定対象のクラスではありません: {sorted(inv_classes)}")
        try:
            kind = _kind_of(raw["check"])
        except RuleError as e:
            raise RuleError(f"{fname} {rid}: {e}") from e
        scope = {k: v for k, v in (raw.get("scope") or {}).items() if v not in (None, "*")}
        effective[rid] = EffectiveRule(
            id=rid, name=raw["name"], applies_to=raw["applies_to"], kind=kind, check=raw["check"],
            scope=scope, on_violation=raw["on_violation"], source=raw["source"], file=fname,
        )
    # 2) 上書きルール：基本ルールと合成し、基本ルールの適用範囲からは除く
    for rid, (raw, fname) in raw_rules.items():
        target = raw.get("overrides")
        if not target:
            continue
        if target not in effective:
            raise RuleError(f"{fname} {rid}: overrides {target!r} が見つからないか、上書きルールを上書きしています")
        base = effective[target]
        scope = deep_merge(base.scope, {k: v for k, v in (raw.get("scope") or {}).items() if v is not None})
        scope = {k: v for k, v in scope.items() if v != "*"}
        check = deep_merge(base.check, raw.get("check") or {})
        try:
            kind = _kind_of(check)
        except RuleError as e:
            raise RuleError(f"{fname} {rid}: {e}") from e
        if kind != base.kind:
            raise RuleError(f"{fname} {rid}: 上書きで check の種類を変えることはできません")
        effective[rid] = EffectiveRule(
            id=rid, name=raw.get("name") or f"{base.name}（{rid}）", applies_to=base.applies_to,
            kind=kind, check=check, scope=scope,
            on_violation=raw.get("on_violation") or base.on_violation,
            source=raw["source"], file=fname, overrides=target,
        )
        base.excluded_scopes.append(scope)
    for r in effective.values():
        _validate_paths(r, r.file)
    rules = sorted(effective.values(), key=lambda r: r.id)
    return CompiledRuleSet(rules=rules, guidelines=sorted(guidelines, key=lambda g: g.id))
