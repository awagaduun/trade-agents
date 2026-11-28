"""normalize: SKOS 辞書で取引先・通貨・費目を概念に対応付ける。

辞書で完全一致しない表記は LLM に候補を出させ、unmapped として人の確認に回す（自動では採用しない）。
"""

from __future__ import annotations

import hashlib
from typing import Any

from pydantic import ValidationError

from ..deps import AgentDeps
from ..state import InvoiceState

_COPY = [
    "document_number", "document_date", "po_number", "bl_number", "contract_number", "declaration_number",
    "registration_number", "incoterms", "country_of_origin", "product_category", "containers",
    "gross_weight", "total_quantity", "total_amount",
]
_BY_KIND = {
    "FreightInvoice": {"containers", "gross_weight"},
    "CommercialInvoice": {"incoterms", "country_of_origin", "product_category"},
    "CustomsBrokerInvoice": {"declaration_number"},
}
_ALL_SPECIFIC = set().union(*_BY_KIND.values())


def _unmapped(deps: AgentDeps, field: str, term: str) -> dict[str, Any]:
    vocab = deps.vocab[field]
    s = deps.llm.suggest_mapping(term, vocab.name, vocab.candidates())
    return {"field": field, "term": term, "candidate": s.candidate, "confidence": s.confidence, "reason": s.reason}


def normalize(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    ex = state.get("extracted") or {}
    kind = ex.get("kind") or "FreightInvoice"
    unmapped: list[dict[str, Any]] = []
    inv: dict[str, Any] = {"kind": kind}
    for k in _COPY:
        if k in _ALL_SPECIFIC and k not in _BY_KIND.get(kind, set()):
            continue
        v = ex.get(k)
        if v not in (None, "", []):
            inv[k] = v
    if "incoterms" in inv:
        inv["incoterms"] = str(inv["incoterms"]).upper().strip()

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
        errors.append(f"未知の請求書種別: {kind}")
    else:
        try:
            model(**{k: v for k, v in inv.items() if k != "kind"})
        except ValidationError as e:
            errors += [f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]
    return {"invoice": inv, "unmapped": unmapped, "schema_errors": errors}
