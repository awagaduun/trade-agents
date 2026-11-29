"""make new-case（scripts/new_case.py）のテスト。

固定データのコピーに new-case をかけ、サンプルが消えること、空の状態でコンパイル・評価が通ること、
別の業務のひな形（判定対象 Target）でルールを1件足せば src/ を変えずに判定できることを確かめる。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from conftest import FIXTURE, REPO


@pytest.fixture(scope="module")
def project(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("newcase")
    shutil.copytree(FIXTURE, root, dirs_exist_ok=True)
    (root / "adoption" / "sample-trade").mkdir(parents=True)
    (root / "adoption" / "sample-trade" / "catalog.yaml").write_text("[]\n", encoding="utf-8")
    env = {**os.environ, "INVOICE_AGENT_ROOT": str(root)}
    subprocess.run([sys.executable, str(REPO / "scripts" / "new_case.py"), "expense-check", "--yes"],
                   check=True, env=env, cwd=root, capture_output=True)
    return root


def _run(root: Path, code: str) -> str:
    env = {**os.environ, "INVOICE_AGENT_ROOT": str(root), "INVOICE_AGENT_RUNTIME": str(root / "data" / "runtime"),
           "INVOICE_AGENT_LLM": "mock"}
    r = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_sample_is_removed(project):
    assert not (project / "data" / "samples").exists()
    assert not (project / "adoption" / "sample-trade").exists()
    assert not list((project / "eval" / "cases").glob("*.yaml"))
    assert not (project / "ontology" / "trade.yaml").exists()
    assert "架空" not in (project / "vocab" / "parties.skos.ttl").read_text(encoding="utf-8")
    for f in (project / "rules").glob("*.yaml"):
        if f.name != "_schema.yaml":
            assert "R-" not in f.read_text(encoding="utf-8"), f.name
    assert (project / "adoption" / "expense-check" / "scope.yaml").exists()
    assert (project / "generated" / "expense-check_pydantic.py").exists()
    assert "expense-check" in (project / "loop" / "journal.md").read_text(encoding="utf-8")


def test_empty_project_compiles_and_evaluates(project):
    out = _run(project, """
        import json
        from invoice_agent.compiler.loader import load_ruleset
        print(json.dumps({"rules": len(load_ruleset().rules)}))
    """)
    assert json.loads(out)["rules"] == 0
    r = subprocess.run([sys.executable, str(REPO / "eval" / "run_eval.py"), "--compare", str(project / "eval" / "baseline.json")],
                       env={**os.environ, "INVOICE_AGENT_ROOT": str(project)}, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_new_domain_rule_works_without_code_change(project):
    """ひな形の判定対象（Target）に、ルールYAMLを1件足すだけで判定が変わる。"""
    rule = [{
        "id": "R-REQ-001", "name": "書類番号が必要", "applies_to": "Target",
        "check": {"required": ["target.document_number"]}, "on_violation": "hold_for_review",
        "source": {"doc": "規程.pdf", "page": 1, "quote": "書類番号の記載を要する"},
    }]
    import yaml

    (project / "rules" / "required.yaml").write_text(yaml.safe_dump(rule, allow_unicode=True), encoding="utf-8")
    out = _run(project, """
        import json
        from invoice_agent.compiler.__main__ import main
        main([])
        from invoice_agent.agent.deps import AgentDeps
        from invoice_agent.agent.runner import AgentRunner
        runner = AgentRunner(AgentDeps.default(dry_run=True), persistent=False)
        ok = runner.process(text="種類: 対象書類\\n書類番号: X-1\\n日付: 2026-12-01\\n通貨: JPY\\n合計: 1000\\n")
        ng = runner.process(text="種類: 対象書類\\n日付: 2026-12-01\\n通貨: JPY\\n合計: 1000\\n")
        print(json.dumps({"ok": [ok["decision"], ok["violations"]], "ng": [ng["decision"], ng["violations"]]}))
    """)
    res = json.loads(out.strip().splitlines()[-1])
    assert res["ok"] == ["auto_register", []]
    assert res["ng"] == ["hold_for_review", ["R-REQ-001"]]
