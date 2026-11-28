"""SKOS 辞書での名寄せ（完全一致）。"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph
from rdflib.namespace import SKOS

from .. import config


def norm(s: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", s).lower().split())


@dataclass
class Vocabulary:
    name: str
    prefix: str
    labels: dict[str, str] = field(default_factory=dict)  # 正規化した表記 → CURIE
    pref: dict[str, str] = field(default_factory=dict)  # CURIE → 代表表記
    notation: dict[str, str] = field(default_factory=dict)  # CURIE → notation

    def lookup(self, term: str | None) -> str | None:
        if not term:
            return None
        return self.labels.get(norm(term))

    def candidates(self) -> list[tuple[str, str]]:
        seen = sorted({(c, lab) for lab, c in self.labels.items()})
        return [(c, lab) for c, lab in seen]


def load_vocab(path: Path, name: str, prefix: str, ns: str) -> Vocabulary:
    g = Graph().parse(path)
    v = Vocabulary(name=name, prefix=prefix)
    for s in sorted(g.subjects(SKOS.inScheme, None)):
        curie = f"{prefix}:{str(s).removeprefix(ns)}"
        prefs = sorted(str(o) for o in g.objects(s, SKOS.prefLabel))
        if prefs:
            v.pref[curie] = prefs[0]
        for p in (SKOS.prefLabel, SKOS.altLabel, SKOS.notation):
            for o in g.objects(s, p):
                v.labels[norm(str(o))] = curie
        for o in g.objects(s, SKOS.notation):
            v.notation[curie] = str(o)
    return v


def load_all(vocab_dir: Path | None = None) -> dict[str, Vocabulary]:
    d = vocab_dir or config.VOCAB_DIR
    return {
        "charge_type": load_vocab(d / "charge_types.skos.ttl", "charge_types", "charge", str(config.CHARGE)),
        "supplier": load_vocab(d / "parties.skos.ttl", "parties", "party", str(config.PARTY)),
        "currency": load_vocab(d / "currencies.skos.ttl", "currencies", "cur", "https://example.org/vocab/currency#"),
    }
