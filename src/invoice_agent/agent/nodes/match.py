"""match: 発注・B/L・契約・輸入申告を KG（Oxigraph）から探し、検証用の RDF グラフを作る。"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from rdflib import Graph

from ... import config
from ...kg.rdf import class_hierarchy, expand, to_graph
from ..deps import AgentDeps
from ..state import InvoiceState

_LOOKUP = {
    "po": ("PurchaseOrder", "po_number"),
    "bl": ("BillOfLading", "bl_number"),
    "contract": ("Contract", "contract_number"),
    "declaration": ("ImportDeclaration", "declaration_number"),
}


def charge_totals(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sums: dict[str, float] = defaultdict(float)
    for line in lines:
        if line.get("charge_type") and line.get("amount") is not None:
            sums[line["charge_type"]] += float(line["amount"])
    return [{"charge_type": k, "amount": round(v, 2)} for k, v in sorted(sums.items())]


def match(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    inv = dict(state["invoice"])
    kind = inv.pop("kind")
    inv["charge_totals"] = charge_totals(inv.get("lines") or [])
    matched: dict[str, str | None] = {}
    g = Graph()
    for root, (cls, number_slot) in _LOOKUP.items():
        iri = deps.store.find(cls, inv.get(number_slot))
        matched[root] = str(iri) if iri else None
        if iri:
            inv[config.ROOTS[root][1]] = str(iri)
            g += deps.store.describe(iri)
    to_graph(inv, kind, g, expand(inv["id"]))
    g += class_hierarchy()
    g.bind("trade", config.TRADE)
    return {
        "invoice": {**state["invoice"], "charge_totals": inv["charge_totals"]},
        "matched": matched,
        "data_graph": g.serialize(format="turtle"),
    }
