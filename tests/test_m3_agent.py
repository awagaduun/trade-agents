"""M3: 請求書を入れて、登録または確認キューまで end-to-end で動く。"""

import yaml

from conftest import INVOICES, make_deps
from invoice_agent.agent.runner import AgentRunner


def test_auto_register(store, tmp_path):
    deps = make_deps(store, tmp_path)
    runner = AgentRunner(deps, runtime_dir=tmp_path / "rt")
    res = runner.process(INVOICES / "F01.txt")
    assert res["decision"] == "auto_register" and res["status"] == "done"
    assert res["registration"]["status"] == "registered"
    assert deps.erp.list()[0]["document_number"] == "INV-F01"
    assert runner.queue() == []


def test_duplicate_registration_is_refused(store, tmp_path):
    runner = AgentRunner(make_deps(store, tmp_path), runtime_dir=tmp_path / "rt")
    runner.process(INVOICES / "F01.txt")
    res = runner.process(INVOICES / "F01.txt")
    assert res["registration"]["status"] == "rejected"


def test_review_queue_survives_restart_and_approval_creates_candidate(store, tmp_path):
    rt = tmp_path / "rt"
    deps = make_deps(store, tmp_path)
    res = AgentRunner(deps, runtime_dir=rt).process(INVOICES / "F03.txt")
    assert res["status"] == "waiting_for_review"
    tid = res["thread_id"]

    # 別プロセスを想定して作り直しても、確認キュー（SQLite チェックポイント）から再開できる
    runner2 = AgentRunner(make_deps(store, tmp_path), runtime_dir=rt)
    assert [q["thread_id"] for q in runner2.queue()] == [tid]
    done = runner2.resume(tid, "approve", reason="B社は港湾混雑の追加費用で2%まで許容と合意済み",
                          reviewer="経理 田中", date="2026-07-05")
    assert done["status"] == "done"
    assert done["registration"]["status"] == "registered"
    assert done["registration"]["approved_by"] == "経理 田中"
    assert runner2.queue() == []

    # learn: 人の判断がルール候補（上書きルール）として書き出される
    [path] = done["candidates"]
    cand = yaml.safe_load(open(path, encoding="utf-8"))[0]
    assert cand["overrides"] == "R-TOL-001"
    assert cand["scope"] == {"supplier": "架空海運B", "valid_from": "2026-07-02"}
    assert cand["check"] == {"tolerance_pct": 2.0}
    assert cand["source"]["quote"].startswith("B社は")
    assert cand["status"] == "candidate"


def test_reject_does_not_register(store, tmp_path):
    deps = make_deps(store, tmp_path)
    runner = AgentRunner(deps, runtime_dir=tmp_path / "rt")
    res = runner.process(INVOICES / "F07.txt")
    done = runner.resume(res["thread_id"], "reject", reason="CIF のため売主へ請求するよう差し戻し")
    assert done["status"] == "done" and done["registration"] is None
    assert deps.erp.list() == []
    assert done["candidates"] == []


def test_unmapped_mapping_by_human_becomes_vocab_candidate(store, tmp_path):
    runner = AgentRunner(make_deps(store, tmp_path), runtime_dir=tmp_path / "rt")
    res = runner.process(INVOICES / "F10.txt")
    done = runner.resume(res["thread_id"], "approve", reason="PSS は繁忙期割増。BAF ではないので雑費扱い",
                         mappings={"Peak Season Surcharge": "charge:misc"})
    [path] = done["candidates"]
    cand = yaml.safe_load(open(path, encoding="utf-8"))
    assert cand == {**cand, "type": "vocab", "concept": "charge:misc", "label": "Peak Season Surcharge"}


def test_llm_does_not_decide(store, tmp_path):
    """説明文を作る LLM が壊れていても、判定（振り分け）は変わらない。"""

    class Broken(type(make_deps(store, tmp_path).llm)):
        def explain(self, invoice, findings):
            raise RuntimeError("down")

    deps = make_deps(store, tmp_path, dry_run=True)
    deps.llm = Broken()
    res = AgentRunner(deps, persistent=False).process(INVOICES / "F03.txt")
    assert res["decision"] == "hold_for_review" and res["violations"] == ["R-TOL-001"]
