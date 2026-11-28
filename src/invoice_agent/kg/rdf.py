"""オントロジー（LinkML）のスロット定義に従って dict を RDF に変換する。

ブランクノードは使わず、入れ子の要素には <親IRI>/<スロット>/<番号> の IRI を振る（出力を決定的にするため）。
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from rdflib import RDF, RDFS, Graph, Literal, URIRef
from rdflib.namespace import XSD

from .. import config
from ..compiler.paths import ontology

CURIE_PREFIXES = {
    "doc": str(config.DOC),
    "party": str(config.PARTY),
    "charge": str(config.CHARGE),
    "trade": str(config.TRADE),
}


def expand(curie: str) -> URIRef:
    if "://" in curie:
        return URIRef(curie)
    prefix, _, local = curie.partition(":")
    if prefix not in CURIE_PREFIXES:
        raise ValueError(f"未知の接頭辞: {curie}")
    return URIRef(CURIE_PREFIXES[prefix] + local)


def _literal(value: Any, rng: str) -> Literal | URIRef:
    if rng == "uriorcurie":
        return expand(str(value))
    if rng == "decimal":
        return Literal(Decimal(str(value)), datatype=XSD.decimal)
    if rng == "float":
        return Literal(float(value), datatype=XSD.double)
    if rng == "integer":
        return Literal(int(value), datatype=XSD.integer)
    if rng == "boolean":
        return Literal(bool(value), datatype=XSD.boolean)
    if rng == "date":
        return Literal(str(value), datatype=XSD.date)
    return Literal(str(value))


def to_graph(obj: dict[str, Any], cls: str, graph: Graph | None = None, subject: URIRef | None = None) -> Graph:
    """obj（オントロジーのクラス cls のインスタンス）を graph に追加する。"""
    g = graph if graph is not None else Graph()
    sv = ontology()
    subj = subject if subject is not None else expand(obj["id"])
    g.add((subj, RDF.type, config.TRADE[cls]))
    slot_names = {s.name for s in sv.class_induced_slots(cls)}
    for key in sorted(obj):
        value = obj[key]
        if key == "id" or value is None or key not in slot_names:
            continue
        slot = sv.induced_slot(key, cls)
        rng = slot.range or "string"
        values = value if isinstance(value, list) else [value]
        for i, v in enumerate(values):
            if v is None:
                continue
            if rng in sv.all_classes():
                child = URIRef(f"{subj}/{key}/{i}")
                g.add((subj, config.TRADE[key], child))
                to_graph(v, rng, g, child)
            else:
                g.add((subj, config.TRADE[key], _literal(v, rng)))
    return g


def class_hierarchy() -> Graph:
    """rdfs:subClassOf（sh:targetClass trade:Invoice が子クラスにも効くようにする）。"""
    g = Graph()
    sv = ontology()
    for name in sorted(sv.all_classes()):
        parent = sv.get_class(name).is_a
        if parent:
            g.add((config.TRADE[name], RDFS.subClassOf, config.TRADE[parent]))
    return g
