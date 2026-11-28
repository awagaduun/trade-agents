"""ノードが使う外部資源（LLM、KG、シェイプ、ERP）。グラフを作るときに一度だけ用意する。"""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

from rdflib import Graph

from .. import config
from ..erp_mock import ErpMock
from ..kg.store import ReferenceStore
from ..kg.vocab import Vocabulary, load_all
from ..llm import LLM, get_llm


def load_generated_pydantic(path: Path | None = None) -> ModuleType:
    path = path or config.PYDANTIC_MODULE
    name = "invoice_agent_generated_trade"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"{path} がありません。make gen を実行してください")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@dataclass
class AgentDeps:
    llm: LLM
    store: ReferenceStore
    shapes: Graph
    rule_index: dict[str, Any]
    vocab: dict[str, Vocabulary]
    models: ModuleType
    erp: ErpMock
    candidates_dir: Path = field(default_factory=lambda: config.CANDIDATES_DIR)
    dry_run: bool = False

    @classmethod
    def default(cls, llm: LLM | None = None, dry_run: bool = False, **kw: Any) -> AgentDeps:
        if not config.RULE_SHAPES.exists():
            raise RuntimeError("generated/rules.shacl.ttl がありません。make gen を実行してください")
        return cls(
            llm=llm or get_llm(),
            store=kw.pop("store", None) or ReferenceStore(),
            shapes=Graph().parse(config.RULE_SHAPES),
            rule_index=json.loads(config.RULE_INDEX.read_text(encoding="utf-8")),
            vocab=load_all(),
            models=load_generated_pydantic(),
            erp=kw.pop("erp", None) or ErpMock(),
            dry_run=dry_run,
            **kw,
        )
