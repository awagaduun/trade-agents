"""route: 違反なし → 自動登録。違反・unmapped・ガイドライン該当・スキーマ不整合 → 人の確認キュー。"""

from __future__ import annotations

from typing import Any

from ..deps import AgentDeps
from ..state import InvoiceState

AUTO = "auto_register"
HOLD = "hold_for_review"


def decide(findings: dict[str, Any]) -> tuple[str, list[str]]:
    reasons = []
    if findings.get("violations"):
        reasons.append("違反あり")
    if findings.get("unmapped"):
        reasons.append("辞書未登録の表記あり")
    if findings.get("guidelines"):
        reasons.append("ガイドライン該当")
    if findings.get("schema_errors"):
        reasons.append("スキーマ不整合")
    return (HOLD if reasons else AUTO), reasons


def route(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    decision, reasons = decide(state["findings"])
    return {"decision": decision, "findings": {**state["findings"], "route_reasons": reasons}}
