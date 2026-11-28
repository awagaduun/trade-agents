"""explain: 違反と出典から担当者向けの理由文を作る。担当は LLM（判定は変えない）。"""

from __future__ import annotations

from typing import Any

from ..deps import AgentDeps
from ..state import InvoiceState


def explain(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    inv = {k: v for k, v in state["invoice"].items() if k not in ("lines",)}
    try:
        text = deps.llm.explain(inv, state["findings"])
    except Exception as e:  # 説明文が作れなくても判定は進める
        text = f"（説明文の作成に失敗しました: {e}）"
    return {"explanation": text}
