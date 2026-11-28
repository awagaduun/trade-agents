"""LangGraph のグラフ定義。

extract → normalize → match → validate → explain → route
  route: 自動登録 → register → learn → END
         確認キュー → human_review（interrupt）→ 承認: register → learn / 却下: learn → END
"""

from __future__ import annotations

from functools import partial
from typing import Any

from langgraph.graph import END, START, StateGraph

from . import nodes
from .deps import AgentDeps
from .nodes.route import AUTO
from .state import InvoiceState

ORDER = ["extract", "normalize", "match", "validate", "explain", "route"]


def _after_route(state: InvoiceState) -> str:
    return "register" if state["decision"] == AUTO else "human_review"


def _after_review(state: InvoiceState) -> str:
    return "register" if state["review"]["decision"] == "approve" else "learn"


def build_graph(deps: AgentDeps, checkpointer: Any = None):
    g = StateGraph(InvoiceState)
    for name in [*ORDER, "human_review", "register", "learn"]:
        g.add_node(name, partial(getattr(nodes, name), deps=deps))
    g.add_edge(START, ORDER[0])
    for a, b in zip(ORDER, ORDER[1:], strict=False):
        g.add_edge(a, b)
    g.add_conditional_edges("route", _after_route, ["register", "human_review"])
    g.add_conditional_edges("human_review", _after_review, ["register", "learn"])
    g.add_edge("register", "learn")
    g.add_edge("learn", END)
    return g.compile(checkpointer=checkpointer)
