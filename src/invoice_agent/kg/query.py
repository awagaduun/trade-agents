"""ルールの項目パスの値を、検証用グラフから取り出す（説明文・learn 用。判定には使わない）。"""

from __future__ import annotations

from rdflib import Graph, URIRef

from ..compiler.paths import parse_path
from ..compiler.shacl import PREFIXES, _Vars, bind_path


def path_values(graph: Graph, invoice: URIRef, path: str, applies_to: str) -> list[object]:
    fp = parse_path(path, applies_to)
    vs = _Vars()
    pattern = " ".join(bind_path(fp, "?out", vs, {})).replace("$this", f"<{invoice}>")
    rows = graph.query(f"{PREFIXES}SELECT ?out WHERE {{ {pattern} }}")
    return [r[0].toPython() for r in rows]


def path_number(graph: Graph, invoice: URIRef, path: str, applies_to: str) -> float | None:
    vals = path_values(graph, invoice, path, applies_to)
    try:
        return float(vals[0]) if vals else None
    except (TypeError, ValueError):
        return None
