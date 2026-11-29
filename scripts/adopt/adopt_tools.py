"""導入スキル（.claude/skills/adopt-*）の決定的な検査をまとめたスクリプト。

AI（Claude Code）が書いた判断カタログやルール下書きを、ここで機械的に確かめる。
src/ のコードは変更せず、公開されている関数だけを使う。

    uv run python scripts/adopt/adopt_tools.py check-catalog adoption/<案件>
    uv run python scripts/adopt/adopt_tools.py trace         adoption/<案件>
    uv run python scripts/adopt/adopt_tools.py draft-rules   adoption/<案件> [--write]

案件フォルダの中身:
    scope.yaml        対象範囲と読む資料（sources）
    catalog.yaml      判断カタログ（1文1件。adopt-2 が作り、adopt-3〜5 が列を足す）
    rule_drafts.yaml  ルールの下書き（adopt-5 が作る）
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(os.environ.get("INVOICE_AGENT_ROOT", Path(__file__).resolve().parents[2]))  # 案件のプロジェクト
KINDS = {"tolerance", "required", "consistency", "derivation", "exception", "guideline", "other"}
STRENGTHS = {"must", "should", "info"}
EXPRESSIBLE = {"compare", "required", "derive", "match_count", "override", "guideline", "not_expressible", "not_a_rule"}
_PAGE_RE = re.compile(r"^--- p\.(\d+) ---$", re.M)


# ---------------------------------------------------------------- 読み込み
def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None


def norm(s: str) -> str:
    """引用の照合用。全角半角をそろえ、空白と文末の句点を除く。"""
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"\s+", "", s).rstrip("。．.")


def load_sources(case_dir: Path) -> dict[str, dict[str, Any]]:
    """scope.yaml の sources を読み、出典名（文書名 / 会議名）→ 本文とページ別本文 を返す。"""
    from invoice_agent.agent.nodes.extract import read_document
    from invoice_agent.rule_miner.miner import source_meta

    scope = load_yaml(case_dir / "scope.yaml") or {}
    out: dict[str, dict[str, Any]] = {}
    for item in scope.get("sources", []):
        path = (ROOT / item["path"]).resolve()
        text = read_document(path)
        meta = source_meta(path, text)
        name = meta.get("meeting") or meta.get("doc")
        pages: dict[int, str] = {}
        parts = _PAGE_RE.split(text)
        for i in range(1, len(parts) - 1, 2):
            pages[int(parts[i])] = parts[i + 1]
        out[name] = {"path": item["path"], "text": text, "pages": pages}
    return out


def source_name(src: dict[str, Any]) -> str | None:
    return src.get("meeting") or src.get("doc")


def quote_found(quote: str, src: dict[str, Any], sources: dict[str, dict[str, Any]]) -> tuple[bool, str]:
    """引用が出典の本文に（ページ指定があればそのページに）そのまま含まれるか。"""
    s = sources.get(source_name(src) or "")
    if s is None:
        return False, f"出典「{source_name(src)}」が scope.yaml の sources にない"
    page = src.get("page")
    if page is not None and s["pages"]:
        body = s["pages"].get(int(page))
        if body is None:
            return False, f"p.{page} が本文にない"
        if norm(quote) in norm(body):
            return True, ""
        return False, ("引用は本文にあるがページが違う" if norm(quote) in norm(s["text"]) else "引用が本文にない")
    return (True, "") if norm(quote) in norm(s["text"]) else (False, "引用が本文にない")


# ---------------------------------------------------------------- check-catalog
def check_catalog(case_dir: Path) -> list[str]:
    catalog = load_yaml(case_dir / "catalog.yaml") or []
    sources = load_sources(case_dir)
    errs: list[str] = []
    seen: set[str] = set()
    for i, e in enumerate(catalog):
        jid = e.get("id", f"#{i}")
        if not re.fullmatch(r"J-\d{3}", str(jid)):
            errs.append(f"{jid}: id は J-000 の形式")
        if jid in seen:
            errs.append(f"{jid}: id が重複")
        seen.add(jid)
        for key in ("source", "quote", "kind", "strength", "applies_to"):
            if not e.get(key):
                errs.append(f"{jid}: {key} がない")
        if e.get("kind") and e["kind"] not in KINDS:
            errs.append(f"{jid}: kind は {sorted(KINDS)} のどれか")
        if e.get("strength") and e["strength"] not in STRENGTHS:
            errs.append(f"{jid}: strength は {sorted(STRENGTHS)} のどれか")
        if e.get("exception_of") and e["exception_of"] not in {c.get("id") for c in catalog}:
            errs.append(f"{jid}: exception_of の {e['exception_of']} がカタログにない")
        if e.get("expressible_as") and e["expressible_as"] not in EXPRESSIBLE:
            errs.append(f"{jid}: expressible_as は {sorted(EXPRESSIBLE)} のどれか")
        if e.get("source") and e.get("quote"):
            ok, why = quote_found(e["quote"], e["source"], sources)
            if not ok:
                errs.append(f"{jid}: {why}（{e['quote']}）")
        errs += _check_fields(jid, e)
    return errs


def _check_fields(jid: str, e: dict[str, Any]) -> list[str]:
    """adopt-3 が書いた maps_to.fields がオントロジーと語彙で解決できるか。"""
    from invoice_agent.compiler.paths import PathError, parse_path

    out = []
    for raw in (e.get("maps_to") or {}).get("fields", []):
        try:
            parse_path(raw, e.get("applies_to") or "Invoice")
        except (PathError, ValueError) as ex:
            out.append(f"{jid}: 項目 {raw} が解決できない（{ex}）")
    return out


# ---------------------------------------------------------------- trace
def _rule_items() -> list[dict[str, Any]]:
    from invoice_agent.compiler.loader import read_yaml_list

    items = []
    for p in sorted((ROOT / "rules").glob("*.yaml")):
        if not p.name.startswith("_"):
            items += [dict(i, _file=p.name) for i in read_yaml_list(p) if isinstance(i, dict)]
    return items


def _pending_candidates() -> dict[str, str]:
    from invoice_agent.candidates import list_candidates

    return {c.id: c.path.name for c in list_candidates() if c.kind != "vocab"}


def _eval_index() -> dict[str, list[str]]:
    idx: dict[str, list[str]] = {}
    for p in sorted((ROOT / "eval" / "cases").glob("*.yaml")):
        case = load_yaml(p) or {}
        exp = case.get("expected") or {}
        for rid in [*(exp.get("violations") or []), *(exp.get("guidelines") or [])]:
            idx.setdefault(rid, []).append(case.get("id", p.stem))
    return idx


def trace(case_dir: Path) -> tuple[str, dict[str, Any]]:
    catalog = load_yaml(case_dir / "catalog.yaml") or []
    sources = load_sources(case_dir)
    rules = _rule_items()
    rule_ids = {r["id"] for r in rules}
    pending = _pending_candidates()
    evals = _eval_index()
    referenced = {e.get("rule_ref") for e in catalog if e.get("rule_ref")}

    rows, by_expr = [], {}
    for e in catalog:
        expr = e.get("expressible_as", "（未判定）")
        by_expr[expr] = by_expr.get(expr, 0) + 1
        ref = e.get("rule_ref")
        if not ref:
            state = "ルールなし" if expr not in {"not_a_rule", "not_expressible"} else "-"
        elif ref in rule_ids:
            state = "ルールあり"
        elif ref in pending:
            state = "候補（未承認）"
        else:
            state = "参照先なし"
        cases = evals.get(ref or "", [])
        rows.append((e["id"], e.get("kind", ""), expr, ref or "", state, ", ".join(cases) or "-", e.get("quote", "")))

    orphan = []  # 出典の引用が資料に見つからないルール
    unref = []  # カタログから参照されていないルール
    for r in rules:
        src = r.get("source") or {}
        ok, why = quote_found(src.get("quote", ""), src, sources)
        if not ok:
            orphan.append((r["id"], why, src.get("quote", "")))
        if r["id"] not in referenced:
            unref.append(r["id"])

    no_eval = [r["id"] for r in rules if r["id"].startswith("R-") and r["id"] not in evals]
    stats = {
        "catalog": len(catalog),
        "by_expressible_as": by_expr,
        "with_rule": sum(1 for r in rows if r[4] == "ルールあり"),
        "candidate_only": sum(1 for r in rows if r[4] == "候補（未承認）"),
        "missing_rule": sum(1 for r in rows if r[4] in {"ルールなし", "参照先なし"}),
        "rules_without_source_text": len(orphan),
        "rules_not_in_catalog": len(unref),
        "rules_without_eval_case": len(no_eval),
    }

    md = ["# トレース表（自動生成：scripts/adopt/adopt_tools.py trace）", ""]
    md += ["## 集計", "", "| 項目 | 値 |", "| --- | --- |"]
    md += [f"| {k} | {v} |" for k, v in stats.items()]
    md += ["", "## 判断カタログ → ルール → 評価ケース", "",
           "| 判断 | 型 | 表現 | ルール | 状態 | 違反になる評価ケース | 引用 |", "| --- | --- | --- | --- | --- | --- | --- |"]
    md += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
    md += ["", "## 出典の引用が資料に見つからないルール（人の確認が必要）", ""]
    md += [f"- {rid}: {why}（{q}）" for rid, why, q in orphan] or ["- なし"]
    md += ["", "## カタログから参照されていないルール", ""]
    md += [f"- {rid}" for rid in unref] or ["- なし"]
    md += ["", "## 違反になる評価ケースがないルール", ""]
    md += [f"- {rid}" for rid in no_eval] or ["- なし"]
    return "\n".join(md) + "\n", stats


# ---------------------------------------------------------------- draft-rules
def draft_rules(case_dir: Path, write: bool = False) -> list[dict[str, Any]]:
    """rule_drafts.yaml の下書きを、既存ルールとの重複判定とスキーマ検証にかける。--write で候補を書き出す。"""
    from invoice_agent.candidates import list_candidates, write_rule_candidate
    from invoice_agent.compiler.loader import schema_errors
    from invoice_agent.rule_miner.miner import find_duplicate, mining_context

    catalog = {e["id"]: e for e in load_yaml(case_dir / "catalog.yaml") or []}
    drafts = load_yaml(case_dir / "rule_drafts.yaml") or []
    context = mining_context()
    pending = [c.data for c in list_candidates() if c.kind != "vocab"]
    report = []
    for d in drafts:
        entry = catalog.get(d.get("catalog"))
        if entry is None:
            report.append({"catalog": d.get("catalog"), "status": "invalid", "detail": "カタログにない判断"})
            continue
        rule = dict(d["rule"])
        src = {k: v for k, v in entry["source"].items() if k in {"doc", "page", "section", "meeting"}}
        src["quote"] = entry["quote"]
        dup = find_duplicate(rule, context, pending)
        if dup:
            report.append({"catalog": entry["id"], "status": "duplicate", "detail": dup})
            continue
        is_g = rule.get("_type") == "guideline"
        probe = {k: v for k, v in rule.items() if k != "_type"}
        probe.update(id="G-999" if is_g else "R-TOL-999", source=src)
        errs = schema_errors(probe, "Guideline" if is_g else "Rule")
        if errs:
            report.append({"catalog": entry["id"], "status": "invalid", "detail": "; ".join(errs)})
            continue
        if write:
            path, errs = write_rule_candidate(rule, src, f"判断カタログ {entry['id']} から（adopt-5）", origin="adopt")
            if path is None:
                report.append({"catalog": entry["id"], "status": "invalid", "detail": "; ".join(errs)})
                continue
            pending.append(load_yaml(path)[0])
            report.append({"catalog": entry["id"], "status": "written", "detail": str(path.relative_to(ROOT))})
        else:
            report.append({"catalog": entry["id"], "status": "new", "detail": "新しい候補（--write で書き出す）"})
    return report


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["check-catalog", "trace", "draft-rules"])
    ap.add_argument("case_dir", type=Path)
    ap.add_argument("--write", action="store_true", help="draft-rules: 新しい候補を rules/_candidates/ に書き出す")
    a = ap.parse_args(argv)
    case_dir = a.case_dir if a.case_dir.is_absolute() else ROOT / a.case_dir

    if a.command == "check-catalog":
        errs = check_catalog(case_dir)
        n = len(load_yaml(case_dir / "catalog.yaml") or [])
        print(f"判断カタログ {n} 件、問題 {len(errs)} 件")
        for e in errs:
            print(f"  - {e}")
        return 1 if errs else 0
    if a.command == "trace":
        md, stats = trace(case_dir)
        (case_dir / "trace.md").write_text(md, encoding="utf-8")
        for k, v in stats.items():
            print(f"{k}: {v}")
        print(f"→ {(case_dir / 'trace.md').relative_to(ROOT)}")
        return 0
    report = draft_rules(case_dir, write=a.write)
    counts: dict[str, int] = {}
    for r in report:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        print(f"  {r['catalog']}: {r['status']}  {r['detail']}")
    total = len(report)
    dup = counts.get("duplicate", 0)
    print(f"下書き {total} 件: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if total:
        print(f"既存ルールの再現率（重複と判定された割合）: {dup}/{total} = {dup / total:.0%}")
    return 1 if counts.get("invalid") else 0


if __name__ == "__main__":
    sys.exit(main())
