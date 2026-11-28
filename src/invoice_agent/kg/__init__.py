"""ナレッジグラフ（Oxigraph 組込みストア）と RDF 変換。"""

from .rdf import CURIE_PREFIXES, class_hierarchy, expand, to_graph
from .store import ReferenceStore

__all__ = ["CURIE_PREFIXES", "ReferenceStore", "class_hierarchy", "expand", "to_graph"]
