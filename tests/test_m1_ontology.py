"""M1: オントロジーと SKOS 辞書、合成データがスキーマ検証を通る。"""

import json

import pytest
from linkml.validator import validate
from pyshacl import validate as shacl_validate
from rdflib import Graph

from invoice_agent import config
from invoice_agent.agent.deps import load_generated_pydantic
from invoice_agent.kg.rdf import class_hierarchy, to_graph
from invoice_agent.kg.store import DOC_DIRS
from invoice_agent.kg.vocab import load_all

REF_DOCS = [(p, cls) for sub, cls in DOC_DIRS.items() for p in sorted((config.SAMPLES / sub).glob("*.json"))]


def test_generated_files_exist():
    for name in ("trade.owl.ttl", "trade.shacl.ttl", "trade_pydantic.py", "rules.shacl.ttl", "rules_index.json"):
        assert (config.GENERATED / name).exists(), name


def test_sample_counts():
    invoices = sorted((config.SAMPLES / "invoices").glob("*.txt"))
    kinds = {k: [p for p in invoices if p.stem.startswith(k)] for k in "FCK"}
    assert all(len(v) >= 10 for v in kinds.values())


@pytest.mark.parametrize("path,cls", REF_DOCS, ids=[p.stem for p, _ in REF_DOCS])
def test_reference_docs_validate_against_linkml(path, cls):
    report = validate(json.loads(path.read_text(encoding="utf-8")), str(config.ONTOLOGY), target_class=cls)
    assert not report.results, [r.message for r in report.results]


def test_reference_docs_conform_to_generated_shacl():
    g = Graph()
    for path, cls in REF_DOCS:
        to_graph(json.loads(path.read_text(encoding="utf-8")), cls, g)
    g += class_hierarchy()
    shapes = Graph().parse(config.GENERATED / "trade.shacl.ttl")
    conforms, _, text = shacl_validate(g, shacl_graph=shapes, inference="none")
    assert conforms, text[:2000]


def test_generated_pydantic_models():
    m = load_generated_pydantic()
    inv = m.FreightInvoice(id="doc:invoice/X", document_number="X", total_amount="10.5", containers=["A"])
    assert str(inv.total_amount) == "10.5"


def test_skos_synonyms_map_to_same_concept():
    v = load_all()["charge_type"]
    assert v.lookup("O/F") == v.lookup("Ocean Freight") == v.lookup("海上運賃") == "charge:ocean_freight"
    assert v.lookup("bunker adjustment factor") == "charge:baf"
    assert v.lookup("Peak Season Surcharge") is None


def test_party_and_currency_vocab():
    vocab = load_all()
    assert vocab["supplier"].lookup("KAIUN-A LINE") == "party:kaiun_a"
    assert vocab["currency"].notation[vocab["currency"].lookup("US$")] == "USD"
