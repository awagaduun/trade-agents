"""M4: 規程1本と会議録2本からルール候補が出て、承認すると rules/ に反映される。"""

from pathlib import Path

import yaml

from conftest import make_deps
from invoice_agent import config
from invoice_agent.agent.runner import AgentRunner
from invoice_agent.candidates import approve_candidate, list_candidates, reject_candidate
from invoice_agent.compiler import load_ruleset
from invoice_agent.llm import MockLLM
from invoice_agent.rule_miner import mine_file

DOCS = [
    config.SAMPLES / "docs" / "支払規程_v3.txt",
    config.SAMPLES / "meetings" / "2026-10-15_定例.txt",
    config.SAMPLES / "meetings" / "2026-11-20_定例.txt",
]


def mine_all(rules_dir: Path) -> list[dict]:
    out = []
    for f in DOCS:
        out += mine_file(f, MockLLM(), rules_dir=rules_dir, cand_dir=rules_dir / "_candidates")
    return out


def test_candidates_are_extracted_with_sources(tmp_rules):
    report = mine_all(tmp_rules)
    written = [r for r in report if r["status"] == "written"]
    dups = {r["of"] for r in report if r["status"] == "duplicate"}
    assert {"R-TOL-001", "R-TOL-001-A", "R-TOL-002", "R-TOL-004", "R-TOL-007"} <= dups
    cands = {c.id: c for c in list_candidates(tmp_rules / "_candidates")}
    assert set(cands) == {"R-TOL-008", "R-TOL-001-B", "G-003"}
    assert len(written) == 3
    assert cands["R-TOL-008"].data["source"] == {
        "doc": "支払規程_v3.pdf", "page": 15, "quote": "通関業者の配送料は料金契約の単価を上限とする"}
    assert cands["R-TOL-001-B"].data["source"]["meeting"] == "2026-11-20 定例"
    assert cands["R-TOL-001-B"].data["scope"] == {"supplier": "架空海運B", "valid_from": "2026-12-01"}


def test_mining_twice_does_not_duplicate(tmp_rules):
    mine_all(tmp_rules)
    second = mine_all(tmp_rules)
    assert not [r for r in second if r["status"] == "written"]


def test_approve_reflects_into_rules_and_compiles(tmp_rules, store, tmp_path):
    mine_all(tmp_rules)
    before = len(load_ruleset(tmp_rules).rules)
    cands = {c.id: c for c in list_candidates(tmp_rules / "_candidates")}
    res = approve_candidate(cands["R-TOL-001-B"].path, rules_dir=tmp_rules)
    assert res["file"] == "tolerance.yaml"
    rs = load_ruleset(tmp_rules)
    assert len(rs.rules) == before + 1
    approved = yaml.safe_load((tmp_rules / "tolerance.yaml").read_text(encoding="utf-8"))
    item = [r for r in approved if r["id"] == "R-TOL-001-B"][0]
    assert "status" not in item and "target_file" not in item
    assert not cands["R-TOL-001-B"].path.exists()  # _approved/ に移動

    # 承認したルールで判定が変わる（2026-12 以降の B社 2% 差 → 許容）
    deps = make_deps(store, tmp_path, rules_dir=tmp_rules, dry_run=True)
    text = (config.SAMPLES / "invoices" / "F03.txt").read_text(encoding="utf-8").replace("2026-07-02", "2026-12-03")
    res = AgentRunner(deps, persistent=False).process(text=text)
    assert res["violations"] == []


def test_edited_candidate_and_guideline(tmp_rules):
    mine_all(tmp_rules)
    cands = {c.id: c for c in list_candidates(tmp_rules / "_candidates")}
    g = cands["G-003"]
    edited = g.path.read_text(encoding="utf-8").replace("あと、", "")
    approve_candidate(g.path, edited, rules_dir=tmp_rules)
    gl = {x.id: x for x in load_ruleset(tmp_rules).guidelines}
    assert gl["G-003"].text.startswith("保険料が")


def test_invalid_edit_is_rolled_back(tmp_rules):
    mine_all(tmp_rules)
    c = {c.id: c for c in list_candidates(tmp_rules / "_candidates")}["R-TOL-008"]
    before = (tmp_rules / "tolerance.yaml").read_text(encoding="utf-8")
    bad = c.path.read_text(encoding="utf-8").replace("delivery_fee", "no_such_charge", 1)
    assert bad != c.path.read_text(encoding="utf-8")
    try:
        approve_candidate(c.path, bad, rules_dir=tmp_rules)
    except Exception:
        pass
    assert (tmp_rules / "tolerance.yaml").read_text(encoding="utf-8") == before
    assert c.path.exists()


def test_reject(tmp_rules):
    mine_all(tmp_rules)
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
