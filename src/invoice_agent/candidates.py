"""ルール候補（rules/_candidates/）の書き出し・一覧・承認・却下。

rule_miner と learn ノードが書き出し、レビュー画面（ui/review_app.py）が承認・却下する。
承認すると rules/<target_file> に追記し、コンパイルし直す。ルールの追加にコード変更は要らない。
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from . import config
from .compiler.loader import RuleError, load_ruleset, read_yaml_list, schema_errors

CANDIDATE_ONLY = ("status", "target_file", "rationale", "_type", "duplicate_of")


@dataclass
class Candidate:
    path: Path
    kind: str  # rule | guideline | vocab
    data: dict[str, Any]

    @property
    def id(self) -> str:
        return self.data.get("id") or self.path.stem


def _all_ids(rules_dir: Path, cand_dir: Path) -> set[str]:
    ids: set[str] = set()
    for p in list(rules_dir.glob("*.yaml")) + list(cand_dir.glob("*.yaml")):
        if p.name.startswith("_"):
            continue
        try:
            for item in read_yaml_list(p):
                if isinstance(item, dict) and item.get("id"):
                    ids.add(str(item["id"]))
        except (yaml.YAMLError, RuleError):
            continue
    return ids


def _series(rule: dict[str, Any]) -> dict[str, str]:
    """ルールの ID の系列と書き込み先（domain.yaml の rule_files）。"""
    check = rule.get("check") or {}
    files = config.RULE_FILES
    kind = next((k for k in ("compare", "required", "match_count", "derive") if k in check), "derive")
    if kind == "derive":
        text = json.dumps(check, ensure_ascii=False)
        for word, series in (files.get("derive_when_field_contains") or {}).items():
            if word in text:
                return series
    return files.get(kind) or {"series": kind[:3].upper(), "file": f"{kind}.yaml"}


def _category(rule: dict[str, Any]) -> str:
    return _series(rule)["series"]


def next_id(rule: dict[str, Any], kind: str, rules_dir: Path, cand_dir: Path) -> str:
    ids = _all_ids(rules_dir, cand_dir)
    if kind == "guideline":
        n = 1 + max([int(i[2:]) for i in ids if re.fullmatch(r"G-\d{3}", i)] or [0])
        return f"G-{n:03d}"
    if rule.get("overrides"):
        base = rule["overrides"]
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if f"{base}-{ch}" not in ids:
                return f"{base}-{ch}"
        raise RuleError(f"{base} の上書きルールIDが尽きました")
    cat = _category(rule)
    n = 1 + max([int(i.split("-")[2]) for i in ids if re.fullmatch(rf"R-{cat}-\d{{3}}", i)] or [0])
    return f"R-{cat}-{n:03d}"


def target_file_for(rule: dict[str, Any], kind: str, rules_dir: Path) -> str:
    if kind == "guideline":
        return "guidelines.yaml"
    if rule.get("overrides"):
        for p in sorted(rules_dir.glob("*.yaml")):
            if p.name.startswith("_"):
                continue
            if any(i.get("id") == rule["overrides"] for i in read_yaml_list(p) if isinstance(i, dict)):
                return p.name
    return _series(rule)["file"]


def _slug(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z_-]+", "_", s).strip("_")[:40] or "candidate"


def write_rule_candidate(
    rule: dict[str, Any], source: dict[str, Any], rationale: str, *,
    rules_dir: Path | None = None, cand_dir: Path | None = None, origin: str = "miner",
) -> tuple[Path | None, list[str]]:
    """候補を1件書き出す。スキーマに合わない候補は書かずにエラーを返す。"""
    rules_dir = rules_dir or config.RULES_DIR
    cand_dir = cand_dir or config.CANDIDATES_DIR
    cand_dir.mkdir(parents=True, exist_ok=True)
    rule = {k: v for k, v in rule.items() if v is not None}
    kind = "guideline" if rule.pop("_type", None) == "guideline" else "rule"
    rule.pop("id", None)
    rule.pop("source", None)
    rid = next_id(rule, kind, rules_dir, cand_dir)
    item: dict[str, Any] = {"id": rid, **rule, "source": {k: v for k, v in source.items() if v is not None}}
    errs = schema_errors(item, "Guideline" if kind == "guideline" else "Rule")
    if errs:
        return None, errs
    if kind == "rule":
        item["status"] = "candidate"
    item["target_file"] = target_file_for(item, kind, rules_dir)
    item["rationale"] = rationale
    path = cand_dir / f"{origin}_{_slug(rid)}.yaml"
    path.write_text(yaml.safe_dump([item], allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path, []


def write_vocab_candidate(concept: str, label: str, source: dict[str, Any], rationale: str,
                          cand_dir: Path | None = None) -> Path:
    cand_dir = cand_dir or config.CANDIDATES_DIR
    cand_dir.mkdir(parents=True, exist_ok=True)
    item = {"type": "vocab", "concept": concept, "label": label, "source": source, "rationale": rationale}
    path = cand_dir / f"vocab_{_slug(concept)}_{_slug(label)}.yaml"
    path.write_text(yaml.safe_dump(item, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def list_candidates(cand_dir: Path | None = None) -> list[Candidate]:
    cand_dir = cand_dir or config.CANDIDATES_DIR
    out = []
    for p in sorted(cand_dir.glob("*.yaml")):
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("type") == "vocab":
            out.append(Candidate(p, "vocab", data))
        elif isinstance(data, list) and data:
            item = data[0]
            out.append(Candidate(p, "guideline" if str(item.get("id", "")).startswith("G-") else "rule", item))
    return out


def _move(path: Path, sub: str) -> Path:
    dest = path.parent / sub
    dest.mkdir(exist_ok=True)
    target = dest / path.name
    shutil.move(str(path), target)
    return target


def reject_candidate(path: Path, reason: str = "") -> Path:
    data = path.read_text(encoding="utf-8")
    note = f"# 却下 {dt.date.today().isoformat()}: {reason}\n" if reason else ""
    path.write_text(note + data, encoding="utf-8")
    return _move(path, "_rejected")


def approve_candidate(path: Path, edited_yaml: str | None = None, *, rules_dir: Path | None = None,
                      vocab_dir: Path | None = None, recompile: bool = True) -> dict[str, Any]:
    """候補を承認して rules/（または vocab/）に反映する。コンパイルに失敗したら元に戻す。"""
    rules_dir = rules_dir or config.RULES_DIR
    vocab_dir = vocab_dir or config.VOCAB_DIR
    text = edited_yaml if edited_yaml is not None else path.read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    if isinstance(data, dict) and data.get("type") == "vocab":
        return _approve_vocab(path, data, vocab_dir)
    item = dict(data[0] if isinstance(data, list) else data)
    target = rules_dir / (item.get("target_file") or "")
    if not item.get("target_file") or not target.exists():
        raise RuleError(f"{path.name}: target_file が rules/ 配下の既存ファイルを指していません")
    for k in CANDIDATE_ONLY:
        item.pop(k, None)
    existing = {str(i.get("id")) for i in read_yaml_list(target) if isinstance(i, dict)}
    if item["id"] in existing:
        raise RuleError(f"{item['id']} は既に {target.name} にあります")
    before = target.read_text(encoding="utf-8")
    block = yaml.safe_dump([item], allow_unicode=True, sort_keys=False)
    header = f"\n# 承認 {dt.date.today().isoformat()}（候補 {path.name} から）\n"
    target.write_text(before.rstrip("\n") + "\n" + header + block, encoding="utf-8")
    try:
        rs = load_ruleset(rules_dir)
    except RuleError:
        target.write_text(before, encoding="utf-8")
        raise
    if recompile and rules_dir == config.RULES_DIR:
        compile_generated()
    moved = _move(path, "_approved")
    return {"id": item["id"], "file": target.name, "rules": len(rs.rules), "archived": str(moved)}


def _approve_vocab(path: Path, data: dict[str, Any], vocab_dir: Path) -> dict[str, Any]:
    concept, label = data["concept"], data["label"]
    prefix, _, local = concept.partition(":")
    files = {"charge": "charge_types.skos.ttl", "party": "parties.skos.ttl"}
    if prefix not in files:
        raise RuleError(f"{concept}: 辞書の接頭辞が不正です")
    f = vocab_dir / files[prefix]
    lang = "ja" if not label.isascii() else "en"
    line = f'{prefix}:{local} skos:altLabel {json.dumps(label, ensure_ascii=False)}@{lang} .\n'
    with f.open("a", encoding="utf-8") as fh:
        fh.write(f"\n# 承認 {dt.date.today().isoformat()}（候補 {path.name} から）\n{line}")
    moved = _move(path, "_approved")
    return {"id": f"{concept}+{label}", "file": f.name, "archived": str(moved)}


def compile_generated() -> None:
    from .compiler.__main__ import main as compile_main

    if compile_main([]) != 0:
        raise RuleError("コンパイルに失敗しました")
