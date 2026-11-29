"""ルールの項目パス（invoice.total_amount、contract.rates[thc].amount など）の解釈。

パスの文法:
    <root>                         書類そのもの（例 po）。required で「対応する書類がある」ことを表す
    <root>.<slot>                  書類の項目（例 invoice.total_amount）
    <root>.<slot>[<concept>].<slot> 費目別の値（例 invoice.charge_totals[ocean_freight].amount）

root は config.ROOTS（domain.yaml）、slot はオントロジー（domain.yaml の ontology）のスロット、
concept は vocab/charge_types.skos.ttl の概念のローカル名。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph
from rdflib.namespace import SKOS

from .. import config

_PATH_RE = re.compile(
    r"^(?P<root>[a-z_]+)"
    r"(?:\.(?P<slot>[a-z_]+)"
    r"(?:\[(?P<concept>[a-z_]+)\]\.(?P<sub>[a-z_]+))?)?$"
)


class PathError(ValueError):
    pass


@dataclass(frozen=True)
class FieldPath:
    raw: str
    root: str
    slot: str | None = None
    concept: str | None = None
    sub: str | None = None

    @property
    def is_document(self) -> bool:
        return self.slot is None


@lru_cache(maxsize=1)
def ontology() -> SchemaView:
    return SchemaView(str(config.ONTOLOGY))


@lru_cache(maxsize=1)
def charge_concepts() -> frozenset[str]:
    g = Graph().parse(config.VOCAB_DIR / "charge_types.skos.ttl")
    return frozenset(
        str(s).removeprefix(str(config.CHARGE))
        for s in g.subjects(SKOS.inScheme, config.CHARGE.scheme)
    )


@lru_cache(maxsize=1)
def supplier_index() -> dict[str, str]:
    """prefLabel / altLabel / notation → party IRI のローカル名。"""
    g = Graph().parse(config.VOCAB_DIR / "parties.skos.ttl")
    idx: dict[str, str] = {}
    for s in g.subjects(SKOS.inScheme, config.PARTY.scheme):
        local = str(s).removeprefix(str(config.PARTY))
        for p in (SKOS.prefLabel, SKOS.altLabel, SKOS.notation):
            for o in g.objects(s, p):
                idx[str(o)] = local
    return idx


def invoice_classes() -> set[str]:
    sv = ontology()
    return set(sv.class_descendants(config.TARGET_CLASS))


def _slots_of(cls: str) -> set[str]:
    sv = ontology()
    names = {s.name for s in sv.class_induced_slots(cls)}
    # 判定対象の親クラス（抽象クラス）を指定したときは、子クラスのスロットも許す
    for d in sv.class_descendants(cls):
        names |= {s.name for s in sv.class_induced_slots(d)}
    return names


def parse_path(raw: str, applies_to: str) -> FieldPath:
    m = _PATH_RE.match(str(raw).strip())
    if not m:
        raise PathError(f"項目パスの書式が不正です: {raw!r}")
    root, slot, concept, sub = m.group("root", "slot", "concept", "sub")
    if root not in config.ROOTS:
        raise PathError(f"{raw!r}: 先頭は {sorted(config.ROOTS)} のどれかにしてください")
    cls = applies_to if root == config.TARGET_ROOT else config.ROOTS[root][0]
    if slot is not None:
        if slot not in _slots_of(cls):
            raise PathError(f"{raw!r}: {cls} にスロット {slot!r} はありません（{config.ONTOLOGY.name}）")
        if concept is not None:
            rng = ontology().induced_slot(slot, cls).range
            if rng != "ChargeAmount":
                raise PathError(f"{raw!r}: [{concept}] は ChargeAmount のスロットにだけ使えます")
            if concept not in charge_concepts():
                raise PathError(f"{raw!r}: 費目 {concept!r} は vocab/charge_types.skos.ttl にありません")
            if sub not in _slots_of("ChargeAmount"):
                raise PathError(f"{raw!r}: ChargeAmount にスロット {sub!r} はありません")
    return FieldPath(raw=str(raw), root=root, slot=slot, concept=concept, sub=sub)
