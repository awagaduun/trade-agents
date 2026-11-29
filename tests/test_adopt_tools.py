"""導入スキルの補助スクリプト（scripts/adopt/adopt_tools.py）のテスト。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("adopt_tools", ROOT / "scripts" / "adopt" / "adopt_tools.py")
at = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(at)

DOC = "data/samples/docs/支払規程_v3.txt"
MEETING = "data/samples/meetings/2026-10-15_定例.txt"


def _case(tmp_path: Path, catalog: list[dict], drafts: list[dict] | None = None) -> Path:
    (tmp_path / "scope.yaml").write_text(
        yaml.safe_dump({"sources": [{"path": DOC, "kind": "doc"}, {"path": MEETING, "kind": "meeting"}]},
                       allow_unicode=True), encoding="utf-8")
    (tmp_path / "catalog.yaml").write_text(yaml.safe_dump(catalog, allow_unicode=True), encoding="utf-8")
    if drafts is not None:
        (tmp_path / "rule_drafts.yaml").write_text(yaml.safe_dump(drafts, allow_unicode=True), encoding="utf-8")
    return tmp_path


def _entry(jid: str, quote: str, page: int | None = 12, **kw) -> dict:
    src = {"doc": "支払規程_v3.pdf", "page": page} if page else {"meeting": "2026-10-15 定例"}
    return {"id": jid, "source": src, "quote": quote, "kind": "tolerance", "strength": "must",
            "applies_to": "FreightInvoice", **kw}


def test_norm_ignores_spaces_width_and_period():
    assert at.norm("運賃は発注額の±1%以内とする。") == at.norm("運賃は 発注額の±1％以内とする")


def test_check_catalog_accepts_exact_quotes(tmp_path):
    case = _case(tmp_path, [
        _entry("J-001", "運賃は発注額の±1%以内とする", maps_to={"fields": ["invoice.total_amount", "po.total_amount"]}),
        _entry("J-002", "A社は燃油サーチャージ変動のため3%まで許容", page=None, kind="exception", exception_of="J-001"),
    ])
    assert at.check_catalog(case) == []


def test_check_catalog_rejects_paraphrase_wrong_page_and_bad_field(tmp_path):
    case = _case(tmp_path, [
        _entry("J-001", "運賃は発注金額の1%まで"),                       # 言い換え
        _entry("J-002", "商品代金は発注額の±0.5%以内とする", page=12),   # 実際は p.13
        _entry("J-003", "運賃は発注額の±1%以内とする", maps_to={"fields": ["invoice.no_such_slot"]}),
    ])
    errs = at.check_catalog(case)
    assert any(e.startswith("J-001") and "本文にない" in e for e in errs)
    assert any(e.startswith("J-002") and "ページが違う" in e for e in errs)
    assert any(e.startswith("J-003") and "解決できない" in e for e in errs)


def test_draft_rules_detects_existing_rule_as_duplicate(tmp_path):
    case = _case(
        tmp_path,
        [_entry("J-001", "運賃は発注額の±1%以内とする"), _entry("J-002", "請求重量は船荷証券の総重量の±2%以内とする")],
        [
            {"catalog": "J-001", "rule": {"name": "運賃", "applies_to": "FreightInvoice", "on_violation": "hold_for_review",
                                         "check": {"compare": "invoice.total_amount", "with": "po.total_amount",
                                                   "tolerance_pct": 1.0}}},
            {"catalog": "J-002", "rule": {"name": "重量", "applies_to": "FreightInvoice", "on_violation": "hold_for_review",
                                         "check": {"compare": "invoice.gross_weight", "with": "bl.gross_weight",
                                                   "tolerance_pct": 9.0}}},
        ],
    )
    report = {r["catalog"]: r for r in at.draft_rules(case, write=False)}
    assert report["J-001"]["status"] == "duplicate" and report["J-001"]["detail"] == "R-TOL-001"
    assert report["J-002"]["status"] == "new"  # 許容差が違うので既存ルールとは別物（書き出しはしない）


def test_trace_reports_rule_and_eval_links(tmp_path):
    case = _case(tmp_path, [_entry("J-001", "運賃は発注額の±1%以内とする", expressible_as="compare", rule_ref="R-TOL-001")])
    md, stats = at.trace(case)
    assert stats["with_rule"] == 1
    assert "F03" in md  # R-TOL-001 違反の評価ケース
