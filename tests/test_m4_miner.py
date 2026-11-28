"""M4: 規程1本と会議録2本からルール候補が出て、承認すると rules/ に反映される。

rules/ にルールが増えても（承認されても）このテストが壊れないよう、
・本物の文書については「候補になるか、既存ルールの重複になるか」を内容で確かめ
・承認の流れはテスト用の文書で確かめる
"""

from pathlib import Path

import pytest
import yaml

from conftest import make_deps
from invoice_agent import config
from invoice_agent.agent.runner import AgentRunner
from invoice_agent.candidates import approve_candidate, list_candidates, reject_candidate
from invoice_agent.compiler import RuleError, load_ruleset
from invoice_agent.llm import MockLLM
from invoice_agent.rule_miner import mine_file

DOCS = [
    config.SAMPLES / "docs" / "支払規程_v3.txt",
    config.SAMPLES / "meetings" / "2026-10-15_定例.txt",
    config.SAMPLES / "meetings" / "2026-11-20_定例.txt",
]

TEST_DOC = """文書名: テスト規程.pdf
--- p.3 ---
通関業者の取扱手数料は料金契約の単価を上限とする。
"""
TEST_MEETING = """会議: 2026-12-10 臨時
佐藤（物流）：架空フォワーダーCは2027年1月1日から運賃の許容差を2.5%とする。
佐藤（物流）：書類作成料が運賃請求に含まれていたら、内訳を確認するのが望ましい。
"""


def mine(paths: list[Path], rules_dir: Path) -> list[dict]:
    out = []
    for f in paths:
        out += mine_file(f, MockLLM(), rules_dir=rules_dir, cand_dir=rules_dir / "_candidates")
    return out


@pytest.fixture
def test_docs(tmp_path) -> list[Path]:
    a, b = tmp_path / "doc.txt", tmp_path / "meeting.txt"
    a.write_text(TEST_DOC, encoding="utf-8")
    b.write_text(TEST_MEETING, encoding="utf-8")
    return [a, b]


def by_id(rules_dir: Path) -> dict:
    return {c.id: c for c in list_candidates(rules_dir / "_candidates")}


def test_real_docs_yield_candidates_or_duplicates(tmp_rules):
    report = mine(DOCS, tmp_rules)
    assert report and {r["status"] for r in report} <= {"written", "duplicate"}
    quotes = {r["quote"]: r for r in report}
    for q in ("運賃は発注額の±1%以内とする", "THCは料金契約の単価を上限とする", "通関業者の配送料は料金契約の単価を上限とする"):
        assert q in quotes
    assert quotes["運賃は発注額の±1%以内とする"] == {**quotes["運賃は発注額の±1%以内とする"], "status": "duplicate", "of": "R-TOL-001"}
    for c in list_candidates(tmp_rules / "_candidates"):
        src = c.data["source"]
        assert src["quote"] and (src.get("meeting") or (src.get("doc") == "支払規程_v3.pdf" and src.get("page")))


def test_candidate_sources_and_ids(tmp_rules, test_docs):
    mine(test_docs, tmp_rules)
    cands = list_candidates(tmp_rules / "_candidates")
    assert len(cands) == 3
    doc_c = next(c for c in cands if c.data.get("source", {}).get("doc") == "テスト規程.pdf")
    assert doc_c.data["source"] == {"doc": "テスト規程.pdf", "page": 3, "quote": "通関業者の取扱手数料は料金契約の単価を上限とする"}
    assert doc_c.data["check"]["compare"] == "invoice.charge_totals[handling_fee].amount"
    ovr = next(c for c in cands if c.data.get("overrides"))
    assert ovr.data["overrides"] == "R-TOL-001" and ovr.id.startswith("R-TOL-001-")
    assert ovr.data["scope"] == {"supplier": "架空フォワーダーC", "valid_from": "2027-01-01"}
    assert ovr.data["source"]["meeting"] == "2026-12-10 臨時"
    assert any(c.kind == "guideline" for c in cands)


def test_mining_twice_does_not_duplicate(tmp_rules, test_docs):
    mine(test_docs, tmp_rules)
    assert not [r for r in mine(test_docs, tmp_rules) if r["status"] == "written"]


def test_approve_reflects_into_rules_and_changes_decision(tmp_rules, test_docs, store, tmp_path):
    mine(test_docs, tmp_rules)
    before = len(load_ruleset(tmp_rules).rules)
    ovr = next(c for c in list_candidates(tmp_rules / "_candidates") if c.data.get("overrides"))

    text = (config.SAMPLES / "invoices" / "F03.txt").read_text(encoding="utf-8")
    text = text.replace("2026-07-02", "2027-01-05").replace("請求元: 架空海運B", "請求元: 架空フォワーダーC")
    deps = make_deps(store, tmp_path, rules_dir=tmp_rules, dry_run=True)
    assert AgentRunner(deps, persistent=False).process(text=text)["violations"] == ["R-TOL-001"]

    res = approve_candidate(ovr.path, rules_dir=tmp_rules)
    assert res["file"] == "tolerance.yaml"
    assert len(load_ruleset(tmp_rules).rules) == before + 1
    item = [r for r in yaml.safe_load((tmp_rules / "tolerance.yaml").read_text(encoding="utf-8")) if r["id"] == ovr.id][0]
    assert "status" not in item and "target_file" not in item
    assert not ovr.path.exists()  # _approved/ に移動

    deps = make_deps(store, tmp_path, rules_dir=tmp_rules, dry_run=True)
    assert AgentRunner(deps, persistent=False).process(text=text)["violations"] == []  # 2% 差は 2.5% 以内


def test_edited_guideline(tmp_rules, test_docs):
    mine(test_docs, tmp_rules)
    g = next(c for c in list_candidates(tmp_rules / "_candidates") if c.kind == "guideline")
    edited = g.path.read_text(encoding="utf-8").replace("内訳を確認するのが望ましい", "請求元に内訳を確認するのが望ましい")
    approve_candidate(g.path, edited, rules_dir=tmp_rules)
    gl = {x.id: x for x in load_ruleset(tmp_rules).guidelines}
    assert "請求元に内訳" in gl[g.id].text


def test_invalid_edit_is_rolled_back(tmp_rules, test_docs):
    mine(test_docs, tmp_rules)
    c = next(c for c in list_candidates(tmp_rules / "_candidates") if "handling_fee" in c.path.read_text(encoding="utf-8"))
    before = (tmp_rules / "tolerance.yaml").read_text(encoding="utf-8")
    bad = c.path.read_text(encoding="utf-8").replace("handling_fee", "no_such_charge", 1)
    with pytest.raises(RuleError):
        approve_candidate(c.path, bad, rules_dir=tmp_rules)
    assert (tmp_rules / "tolerance.yaml").read_text(encoding="utf-8") == before
    assert c.path.exists()


def test_reject(tmp_rules, test_docs):
    mine(test_docs, tmp_rules)
    c = list_candidates(tmp_rules / "_candidates")[0]
    moved = reject_candidate(c.path, "不要")
    assert moved.parent.name == "_rejected" and not c.path.exists()


def test_vocab_candidate_approval(tmp_path):
    vocab = tmp_path / "vocab"
    vocab.mkdir()
    for f in config.VOCAB_DIR.glob("*.ttl"):
        (vocab / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    from invoice_agent.candidates import write_vocab_candidate
    from invoice_agent.kg.vocab import load_all

    p = write_vocab_candidate("charge:misc", "Peak Season Surcharge", {"meeting": "m", "quote": "q"}, "r", tmp_path / "c")
    approve_candidate(p, vocab_dir=vocab)
    assert load_all(vocab)["charge_type"].lookup("peak season surcharge") == "charge:misc"
