"""human_review: 確認キュー。LangGraph の interrupt で止まり、人の判断で再開する。"""

from __future__ import annotations

from typing import Any

from langgraph.types import interrupt

from ..deps import AgentDeps
from ..state import InvoiceState


def human_review(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    inv = state["invoice"]
    answer = interrupt({
        "invoice": {k: inv.get(k) for k in ("id", "kind", "document_number", "supplier", "supplier_name_raw",
                                             "total_amount", "currency", "document_date")},
        "explanation": state.get("explanation"),
        "reasons": state["findings"].get("route_reasons", []),
        "question": "承認（approve）か却下（reject）かと、その理由を入力してください",
    })
    if not isinstance(answer, dict) or answer.get("decision") not in ("approve", "reject"):
        raise ValueError("再開には {'decision': 'approve'|'reject', 'reason': '...'} を渡してください")
    return {"review": answer}
