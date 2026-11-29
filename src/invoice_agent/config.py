"""リポジトリ内のパスと名前空間。業務固有の設定は domain.yaml から読む。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from rdflib import Namespace

ROOT = Path(os.environ.get("INVOICE_AGENT_ROOT", Path(__file__).resolve().parents[2]))
DOMAIN_FILE = ROOT / "domain.yaml"


def _load_domain() -> dict[str, Any]:
    if not DOMAIN_FILE.exists():
        raise RuntimeError(f"{DOMAIN_FILE} がありません（業務の設定ファイル）")
    return yaml.safe_load(DOMAIN_FILE.read_text(encoding="utf-8")) or {}


DOMAIN: dict[str, Any] = _load_domain()

ONTOLOGY = ROOT / DOMAIN["ontology"]
RULE_SCHEMA = ROOT / "rules" / "_schema.yaml"
RULES_DIR = ROOT / "rules"
CANDIDATES_DIR = RULES_DIR / "_candidates"
VOCAB_DIR = ROOT / "vocab"
GENERATED = ROOT / "generated"
SAMPLES = ROOT / "data" / "samples"
REFERENCE_DATA = ROOT / DOMAIN.get("reference_data", "data/samples")
RUNTIME = Path(os.environ.get("INVOICE_AGENT_RUNTIME", ROOT / "data" / "runtime"))

RULE_SHAPES = GENERATED / "rules.shacl.ttl"
RULE_INDEX = GENERATED / "rules_index.json"
PYDANTIC_MODULE = GENERATED / f"{ONTOLOGY.stem}_pydantic.py"

TRADE = Namespace(DOMAIN.get("namespace", "https://example.org/trade#"))  # オントロジーの名前空間
CHARGE = Namespace("https://example.org/vocab/charge#")
PARTY = Namespace("https://example.org/vocab/party#")
RULE = Namespace("https://example.org/rule#")
DOC = Namespace("https://example.org/doc/")

# 判定対象の書類
TARGET_ROOT: str = DOMAIN["target"].get("root", "invoice")
TARGET_CLASS: str = DOMAIN["target"]["class"]
TARGET_KINDS: dict[str, str] = dict(DOMAIN["target"].get("kinds") or {})
DEFAULT_KIND: str = DOMAIN["target"].get("default_kind") or next(iter(TARGET_KINDS), TARGET_CLASS)

# 照合の相手になる書類: root → {class, key, link, dir}
REFERENCES: dict[str, dict[str, str]] = dict(DOMAIN.get("references") or {})

# ルールのパス表記の先頭（root）→ オントロジーのクラスと、判定対象からのリンク
ROOTS: dict[str, tuple[str, str | None]] = {
    TARGET_ROOT: (TARGET_CLASS, None),
    **{r: (ref["class"], ref["link"]) for r, ref in REFERENCES.items()},
}

# 書類の項目の表記 → スロット（モック LLM の抽出で使う）
LABELS: dict[str, str] = dict(DOMAIN.get("labels") or {})

# ルール候補の ID の系列と書き込み先
RULE_FILES: dict[str, Any] = dict(DOMAIN.get("rule_files") or {})
