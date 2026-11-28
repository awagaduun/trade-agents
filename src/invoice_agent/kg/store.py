"""照合相手の書類（発注・B/L・契約・輸入申告）と語彙を入れる Oxigraph ストア。

サーバーは立てず、プロセス内に組み込んで使う。
"""

from __future__ import annotations

import json
from pathlib import Path

import pyoxigraph as ox
from rdflib import Graph, URIRef

from .. import config
from .rdf import to_graph

DOC_DIRS = {
    "po": "PurchaseOrder",
    "bl": "BillOfLading",
    "contracts": "Contract",
    "declarations": "ImportDeclaration",
}


class ReferenceStore:
    def __init__(self, samples_dir: Path | None = None, vocab_dir: Path | None = None) -> None:
        self.store = ox.Store()
        samples_dir = samples_dir or config.SAMPLES
        vocab_dir = vocab_dir or config.VOCAB_DIR
        g = Graph()
        for sub, cls in DOC_DIRS.items():
            for f in sorted((samples_dir / sub).glob("*.json")):
                to_graph(json.loads(f.read_text(encoding="utf-8")), cls, g)
        for f in sorted(vocab_dir.glob("*.ttl")):
            g.parse(f)
        self.store.load(g.serialize(format="nt", encoding="utf-8"), format=ox.RdfFormat.N_TRIPLES)

    def __len__(self) -> int:
        return len(self.store)

    def find(self, cls: str, number: str | None) -> URIRef | None:
        """書類番号から書類の IRI を探す。"""
        if not number:
            return None
        q = (
            f"SELECT ?d WHERE {{ ?d a <{config.TRADE[cls]}> ; "
            f"<{config.TRADE.document_number}> {json.dumps(number, ensure_ascii=False)} }} LIMIT 1"
        )
        for row in self.store.query(q):
            return URIRef(row["d"].value)
        return None

    def describe(self, iri: URIRef) -> Graph:
        """書類とその入れ子要素（<iri>/... ）の三つ組を rdflib のグラフで返す。"""
        q = (
            "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o . "
            f'FILTER(?s = <{iri}> || STRSTARTS(STR(?s), "{iri}/")) }}'
        )
        data = self.store.query(q).serialize(format=ox.RdfFormat.N_TRIPLES)
        return Graph().parse(data=data, format="nt")

    def construct(self, sparql: str) -> Graph:
        data = self.store.query(sparql).serialize(format=ox.RdfFormat.N_TRIPLES)
        return Graph().parse(data=data, format="nt")
