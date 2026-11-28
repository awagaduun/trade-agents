"""validate: pySHACL で検証する。合否はここで決まる（LLM は関与しない）。

違反レポートには必ずルールIDと出典を含める。
"""

from __future__ import annotations

from typing import Any

from pyshacl import validate as shacl_validate
from rdflib import Graph, URIRef
from rdflib.namespace import SH

from ... import config
from ...kg.query import path_number
from ...kg.rdf import expand
from ..deps import AgentDeps
from ..state import InvoiceState

_SEVERITY = {SH.Violation: "violation", SH.Warning: "warning", SH.Info: "info"}


def run_shacl(data: Graph, shapes: Graph) -> list[dict[str, Any]]:
    _conforms, results, _text = shacl_validate(
        data, shacl_graph=shapes, inference="none", allow_warnings=True, allow_infos=True,
    )
    out = []
    for r in results.subjects(SH.resultSeverity, None):
        shape = results.value(r, SH.sourceShape)
        rule_id = shapes.value(shape, config.TRADE.rule_id)
        out.append({
            "rule_id": str(rule_id) if rule_id else str(shape),
            "severity": _SEVERITY.get(results.value(r, SH.resultSeverity), "violation"),
            "focus": str(results.value(r, SH.focusNode)),
            "value": str(results.value(r, SH.value) or ""),
            "message": str(results.value(r, SH.resultMessage) or ""),
        })
    out.sort(key=lambda x: (x["rule_id"], x["value"]))
    return out


def validate(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    data = Graph().parse(data=state["data_graph"], format="turtle")
    raw = run_shacl(data, deps.shapes)
    rules = deps.rule_index["rules"]
    guidelines = deps.rule_index["guidelines"]
    inv_iri = URIRef(expand(state["invoice"]["id"]))
    findings: dict[str, Any] = {"violations": [], "warnings": [], "guidelines": [], "unmapped": state.get("unmapped", [])}
    for r in raw:
        if r["rule_id"] in guidelines:
            g = guidelines[r["rule_id"]]
            findings["guidelines"].append({**r, "name": g["name"], "text": g["text"], "source": g["source"]})
            continue
        meta = rules.get(r["rule_id"], {})
        item = {**r, "name": meta.get("name", r["rule_id"]), "source": meta.get("source", {}), "kind": meta.get("kind")}
        if meta.get("kind") == "compare":
            c = meta["check"]
            item["values"] = {
                "compare": path_number(data, inv_iri, c["compare"], meta["applies_to"]),
                "with": path_number(data, inv_iri, c["with"], meta["applies_to"]),
            }
        findings["violations" if r["severity"] == "violation" else "warnings"].append(item)
    # 同じルールの複数結果（required の項目ごとなど）はそのまま残す
    if state.get("schema_errors"):
        findings["schema_errors"] = state["schema_errors"]
    return {"findings": findings}
