"""M2: ルールコンパイラ（rules/*.yaml → SHACL-SPARQL）と pySHACL による判定。"""

from pathlib import Path

import pytest
import yaml

from invoice_agent.compiler import RuleError, compile_to_shacl, load_ruleset


def write(d: Path, name: str, items: list) -> None:
    (d / name).write_text(yaml.safe_dump(items, allow_unicode=True), encoding="utf-8")


def test_ruleset_size_and_kinds():
    rs = load_ruleset()
    assert len(rs.rules) >= 20
    assert {r.kind for r in rs.rules} == {"compare", "required", "derive", "match_count"}
    assert all(r.source.get("quote") for r in rs.rules)


def test_override_is_merged_and_excluded_from_base():
    rules = {r.id: r for r in load_ruleset().rules}
    a = rules["R-TOL-001-A"]
    assert a.check["tolerance_pct"] == 3.0
    assert a.check["compare"] == "invoice.total_amount"  # 基本ルールから引き継ぐ
    assert a.applies_to == "FreightInvoice"
    assert a.scope == {"supplier": "架空海運A", "valid_from": "2026-10-15"}
    assert a.scope in rules["R-TOL-001"].excluded_scopes  # 上書きが増えても壊れないよう「含む」で確かめる


def test_compile_is_deterministic():
    a = compile_to_shacl(load_ruleset()).serialize(format="turtle")
    b = compile_to_shacl(load_ruleset()).serialize(format="turtle")
    assert a == b


BASE = {
    "id": "R-TOL-900", "name": "テスト", "applies_to": "FreightInvoice",
    "check": {"compare": "invoice.total_amount", "with": "po.total_amount", "tolerance_pct": 1},
    "on_violation": "hold_for_review", "source": {"doc": "x.pdf", "page": 1, "quote": "q"},
}


@pytest.mark.parametrize("patch,msg", [
    ({"source": {"doc": "x.pdf", "page": 1}}, "quote"),
    ({"source": {"quote": "q"}}, "doc"),
    ({"check": {"compare": "invoice.no_such_slot", "with": "po.total_amount"}}, "no_such_slot"),
    ({"check": {"compare": "invoice.total_amount", "with": "po.total_amount", "required": ["po"]}}, "1つだけ"),
    ({"scope": {"supplier": "存在しない会社"}}, "parties"),
    ({"applies_to": "PurchaseOrder"}, "判定対象のクラス"),
    ({"check": {"compare": "invoice.charge_totals[no_such_charge].amount", "with": "po.total_amount"}}, "費目"),
    ({"overrides": "R-NONE-001", "name": None}, "overrides"),
])
def test_invalid_rules_are_rejected(tmp_path, patch, msg):
    rule = {**BASE, **patch}
    rule = {k: v for k, v in rule.items() if v is not None}
    write(tmp_path, "t.yaml", [rule])
    with pytest.raises(RuleError, match=msg):
        load_ruleset(tmp_path)


def test_duplicate_ids_rejected(tmp_path):
    write(tmp_path, "a.yaml", [BASE])
    write(tmp_path, "b.yaml", [BASE])
    with pytest.raises(RuleError, match="重複"):
        load_ruleset(tmp_path)


def test_candidates_are_not_loaded(tmp_path):
    write(tmp_path, "a.yaml", [BASE, {**BASE, "id": "R-TOL-901", "status": "candidate"}])
    assert [r.id for r in load_ruleset(tmp_path).rules] == ["R-TOL-900"]
