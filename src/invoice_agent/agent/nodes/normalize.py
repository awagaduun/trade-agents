"""normalize: SKOS 辞書で取引先・通貨・費目を概念に対応付ける。

辞書で完全一致しない表記は LLM に候補を出させ、unmapped として人の確認に回す（自動では採用しない）。
"""

from __future__ import annotations

import hashlib
from typing import Any

from pydantic import ValidationError

from ... import config
from ...compiler.paths import ontology
from ..deps import AgentDeps
from ..state import InvoiceState

# エンジンが自分で埋めるスロット（抽出結果からはコピーしない）
_ENGINE_SLOTS = {"id", "supplier", "supplier_name_raw", "currency", "lines", "charge_totals", "unmapped"}


def _copy_slots(kind: str) -> dict[str, tuple[str, bool]]:
    """種類 kind のクラスのスロットのうち、抽出結果からそのまま写すもの → (range, multivalued)。"""
    sv = ontology()
    links = {ref["link"] for ref in config.REFERENCES.values()}
    if kind not in sv.all_classes():
        return {}
    return {
        s.name: (s.range or "string", bool(s.multivalued))
        for s in sv.class_induced_slots(kind)
        if s.name not in _ENGINE_SLOTS and s.name not in links
    }


def _enum_value(value: object, enum_name: str) -> object:
    """列挙型の値は大文字小文字と前後の空白の違いを吸収する（例 'fob ' → 'FOB'）。"""
    allowed = list(ontology().get_enum(enum_name).permissible_values or {})
    key = str(value).strip().upper()
    return next((a for a in allowed if a.upper() == key), str(value).strip())


def _unmapped(deps: AgentDeps, field: str, term: str) -> dict[str, Any]:
    vocab = deps.vocab[field]
    s = deps.llm.suggest_mapping(term, vocab.name, vocab.candidates())
    return {"field": field, "term": term, "candidate": s.candidate, "confidence": s.confidence, "reason": s.reason}


def normalize(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    ex = state.get("extracted") or {}
    kind = ex.get("kind") or config.DEFAULT_KIND
    unmapped: list[dict[str, Any]] = []
    inv: dict[str, Any] = {"kind": kind}
    enums = set(ontology().all_enums())
    for k, (rng, _multi) in _copy_slots(kind).items():
        v = ex.get(k)
        if v in (None, "", []):
            continue
        inv[k] = _enum_value(v, rng) if rng in enums else v

    raw_sup = ex.get("supplier_name_raw")
    if raw_sup:
        inv["supplier_name_raw"] = raw_sup
        sup = deps.vocab["supplier"].lookup(raw_sup)
        if sup:
            inv["supplier"] = sup
        else:
            unmapped.append(_unmapped(deps, "supplier", raw_sup))

    raw_cur = ex.get("currency_raw") or ex.get("currency")
    if raw_cur:
        cur = deps.vocab["currency"].lookup(raw_cur)
        if cur:
            inv["currency"] = deps.vocab["currency"].notation[cur]
        else:
            unmapped.append(_unmapped(deps, "currency", raw_cur))

    lines = []
    for line in ex.get("lines") or []:
        label = line.get("label_raw") or ""
        item = {k: line.get(k) for k in ("quantity", "unit_price", "amount") if line.get(k) is not None}
        item["label_raw"] = label
        concept = deps.vocab["charge_type"].lookup(label)
        if concept:
            item["charge_type"] = concept
        else:
            item["unmapped"] = True
            unmapped.append(_unmapped(deps, "charge_type", label))
        lines.append(item)
    inv["lines"] = lines

    key = f"{inv.get('supplier_name_raw', '')}|{inv.get('document_number', '')}|{state.get('input_path', '')}"
    inv["id"] = f"doc:invoice/{inv.get('document_number') or hashlib.sha1(key.encode()).hexdigest()[:12]}"

    # LinkML から生成した Pydantic モデルで型を確かめる
    errors: list[str] = []
    model = getattr(deps.models, kind, None)
    if model is None:
        errors.append(f"未知の書類の種類: {kind}")
    else:
        try:
            model(**{k: v for k, v in inv.items() if k != "kind"})
        except ValidationError as e:
            errors += [f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]
    return {"invoice": inv, "unmapped": unmapped, "schema_errors": errors}
