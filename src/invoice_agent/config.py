"""リポジトリ内のパスと名前空間。"""

from __future__ import annotations

import os
from pathlib import Path

from rdflib import Namespace

ROOT = Path(os.environ.get("INVOICE_AGENT_ROOT", Path(__file__).resolve().parents[2]))

ONTOLOGY = ROOT / "ontology" / "trade.yaml"
RULE_SCHEMA = ROOT / "rules" / "_schema.yaml"
RULES_DIR = ROOT / "rules"
CANDIDATES_DIR = RULES_DIR / "_candidates"
VOCAB_DIR = ROOT / "vocab"
GENERATED = ROOT / "generated"
SAMPLES = ROOT / "data" / "samples"
RUNTIME = Path(os.environ.get("INVOICE_AGENT_RUNTIME", ROOT / "data" / "runtime"))

RULE_SHAPES = GENERATED / "rules.shacl.ttl"
RULE_INDEX = GENERATED / "rules_index.json"
PYDANTIC_MODULE = GENERATED / "trade_pydantic.py"

TRADE = Namespace("https://example.org/trade#")
CHARGE = Namespace("https://example.org/vocab/charge#")
PARTY = Namespace("https://example.org/vocab/party#")
RULE = Namespace("https://example.org/rule#")
DOC = Namespace("https://example.org/doc/")

# ルールのパス表記の先頭（root）→ オントロジーのクラスと、請求書からのリンク
ROOTS: dict[str, tuple[str, str | None]] = {
    "invoice": ("Invoice", None),
    "po": ("PurchaseOrder", "matched_po"),
    "bl": ("BillOfLading", "matched_bl"),
    "contract": ("Contract", "matched_contract"),
    "declaration": ("ImportDeclaration", "matched_declaration"),
}
