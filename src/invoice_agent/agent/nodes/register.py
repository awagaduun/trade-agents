"""register: ERP モックに登録する。"""

from __future__ import annotations

from typing import Any

from ...erp_mock import DuplicateInvoiceError
from ..deps import AgentDeps
from ..state import InvoiceState


def register(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    if deps.dry_run:
        return {"registration": {"status": "dry_run"}}
    review = state.get("review") or {}
    try:
        rec = deps.erp.register(state["invoice"], approved_by=review.get("reviewer"))
    except DuplicateInvoiceError as e:
        return {"registration": {"status": "rejected", "reason": str(e)}}
    return {"registration": rec}
