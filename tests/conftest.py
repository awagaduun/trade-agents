from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

os.environ["INVOICE_AGENT_LLM"] = "mock"  # テストは課金 API を呼ばない

from invoice_agent import config  # noqa: E402

ROOT = config.ROOT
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
