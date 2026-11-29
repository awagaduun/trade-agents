from __future__ import annotations

import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

os.environ["INVOICE_AGENT_LLM"] = "mock"  # テストは課金 API を呼ばない

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "sample-trade"


def _prepare_project() -> Path:
    """固定データ（tests/fixtures/sample-trade）を一時ディレクトリにコピーし、generated/ を作る。

    テストはリポジトリ直下のプロジェクト（案件の rules/ や data/）に依存しない。
    直下のサンプルを make new-case で消しても、ここでエンジンを検証できる。
    """
    root = Path(tempfile.mkdtemp(prefix="invoice-agent-test-"))
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    shutil.copytree(FIXTURE, root, dirs_exist_ok=True)
    env = {**os.environ, "INVOICE_AGENT_ROOT": str(root), "INVOICE_AGENT_RUNTIME": str(root / "data" / "runtime")}
    onto = root / "ontology" / "trade.yaml"
    gen = root / "generated"
    gen.mkdir()
    bindir = Path(sys.executable).parent
    for tool, args, out in (
        ("gen-owl", ["--no-metadata"], "trade.owl.ttl"),
        ("gen-shacl", ["--no-metadata"], "trade.shacl.ttl"),
        ("gen-pydantic", ["--meta", "None"], "trade_pydantic.py"),
    ):
        with open(gen / out, "w", encoding="utf-8") as f:
            subprocess.run([str(bindir / tool), *args, str(onto)], stdout=f, stderr=subprocess.DEVNULL, check=True, env=env)
    subprocess.run([sys.executable, "-m", "invoice_agent.compiler"], check=True, env=env, stdout=subprocess.DEVNULL)
    return root


if "INVOICE_AGENT_ROOT" not in os.environ:
    _root = _prepare_project()
    os.environ["INVOICE_AGENT_ROOT"] = str(_root)
    os.environ["INVOICE_AGENT_RUNTIME"] = str(_root / "data" / "runtime")

from invoice_agent import config  # noqa: E402

ROOT = config.ROOT  # テスト用プロジェクト（固定データのコピー）
INVOICES = config.SAMPLES / "invoices"


@pytest.fixture(scope="session")
def store():
    from invoice_agent.kg import ReferenceStore

    return ReferenceStore()


@pytest.fixture
def tmp_rules(tmp_path: Path) -> Path:
    """rules/ の作業用コピー（候補の承認テストなどで本物を書き換えないため）。"""
    d = tmp_path / "rules"
    shutil.copytree(config.RULES_DIR, d, ignore=shutil.ignore_patterns("_candidates"))
    (d / "_candidates").mkdir()
    return d


def make_deps(store, tmp_path: Path, rules_dir: Path | None = None, dry_run: bool = False):
    from invoice_agent.agent.deps import AgentDeps
    from invoice_agent.compiler import compile_to_shacl, load_ruleset
    from invoice_agent.erp_mock import ErpMock
    from invoice_agent.llm import MockLLM

    deps = AgentDeps.default(
        llm=MockLLM(), dry_run=dry_run, store=store, erp=ErpMock(tmp_path / "erp.jsonl"),
        candidates_dir=tmp_path / "candidates",
    )
    if rules_dir is not None:
        rs = load_ruleset(rules_dir)
        deps.shapes = compile_to_shacl(rs)
        deps.rule_index = rs.index()
    return deps
