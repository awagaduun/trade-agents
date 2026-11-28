"""M2: 合成請求書を通して、ルールごとの判定（違反になる／ならない）を確かめる。"""

import pytest

from conftest import INVOICES
from invoice_agent.agent.runner import AgentRunner


@pytest.fixture(scope="module")
def runner(store, tmp_path_factory):
    from conftest import make_deps

    return AgentRunner(make_deps(store, tmp_path_factory.mktemp("v"), dry_run=True), persistent=False)


@pytest.mark.parametrize("case,expected", [
    ("F01", []),
    ("F03", ["R-TOL-001"]),
    ("F04", []),              # A社は 2026-10-15 以降 3% まで許容
    ("F05", ["R-TOL-001"]),   # 上書きの有効開始前
    ("F06", ["R-MAT-002"]),
    ("F07", ["R-INC-001"]),
    ("C06", ["R-INC-002", "R-TOL-002"]),
    ("K08", ["R-REQ-004"]),
])
def test_violations(runner, case, expected):
    res = runner.process(INVOICES / f"{case}.txt")
    assert res["violations"] == expected


def test_violation_report_has_rule_id_and_source(runner):
    res = runner.process(INVOICES / "F03.txt")
    v = res["findings"]["violations"][0]
    assert v["rule_id"] == "R-TOL-001"
    assert v["source"]["doc"] == "支払規程_v3.pdf" and v["source"]["page"] == 12
    assert v["values"] == {"compare": 1530.0, "with": 1500.0}
    assert "R-TOL-001" in res["explanation"] and "支払規程_v3.pdf" in res["explanation"]


def test_guideline_routes_to_review_but_is_not_a_violation(runner):
    res = runner.process(INVOICES / "F09.txt")
    assert res["violations"] == [] and res["guidelines"] == ["G-001"]
    assert res["decision"] == "hold_for_review"
    assert "【推奨】" in res["explanation"]


def test_unmapped_charge_gets_llm_candidate_but_is_not_adopted(runner):
    res = runner.process(INVOICES / "F10.txt")
    u = res["findings"]["unmapped"][0]
    assert u["term"] == "Peak Season Surcharge" and u["candidate"]
    line = [x for x in res["invoice"]["lines"] if x["label_raw"] == "Peak Season Surcharge"][0]
    assert line.get("unmapped") is True and "charge_type" not in line
