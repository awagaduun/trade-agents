"""エージェントの実行口。CLI・レビュー画面・評価から使う。

確認キューは LangGraph のチェックポイント（SQLite）で永続化する。処理を止めたスレッドを
queue.json に記録し、人の判断（resume）で再開する。
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from .. import config
from .deps import AgentDeps
from .graph import build_graph


class AgentRunner:
    def __init__(self, deps: AgentDeps | None = None, runtime_dir: Path | None = None, persistent: bool = True):
        self.deps = deps or AgentDeps.default()
        self.runtime = runtime_dir or config.RUNTIME
        if persistent and not self.deps.dry_run:
            self.runtime.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.runtime / "checkpoints.sqlite", check_same_thread=False)
            self.checkpointer: Any = SqliteSaver(conn)
        else:
            self.checkpointer = InMemorySaver()
        self.graph = build_graph(self.deps, checkpointer=self.checkpointer)
        self.queue_path = self.runtime / "queue.json"

    # 確認キューの索引 ----------------------------------------------------------
    def _load_queue(self) -> dict[str, Any]:
        if self.deps.dry_run or not self.queue_path.exists():
            return {}
        return json.loads(self.queue_path.read_text(encoding="utf-8"))

    def _save_queue(self, q: dict[str, Any]) -> None:
        if self.deps.dry_run:
            return
        self.queue_path.parent.mkdir(parents=True, exist_ok=True)
        self.queue_path.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")

    def queue(self) -> list[dict[str, Any]]:
        return sorted(self._load_queue().values(), key=lambda x: x["queued_at"])

    # 実行 ---------------------------------------------------------------------
    def _summary(self, thread_id: str) -> dict[str, Any]:
        snap = self.graph.get_state({"configurable": {"thread_id": thread_id}})
        s = snap.values
        findings = s.get("findings") or {}
        return {
            "thread_id": thread_id,
            "status": "waiting_for_review" if snap.next else "done",
            "decision": s.get("decision"),
            "invoice": s.get("invoice"),
            "violations": sorted({v["rule_id"] for v in findings.get("violations", [])}),
            "warnings": sorted({v["rule_id"] for v in findings.get("warnings", [])}),
            "guidelines": sorted({g["rule_id"] for g in findings.get("guidelines", [])}),
            "unmapped": sorted({u["term"] for u in findings.get("unmapped", [])}),
            "findings": findings,
            "explanation": s.get("explanation"),
            "registration": s.get("registration"),
            "review": s.get("review"),
            "candidates": s.get("candidates", []),
            "errors": s.get("errors", []),
        }

    def process(self, path: str | Path | None = None, text: str | None = None, thread_id: str | None = None) -> dict[str, Any]:
        thread_id = thread_id or uuid.uuid4().hex[:12]
        cfg = {"configurable": {"thread_id": thread_id}}
        state: dict[str, Any] = {}
        if path is not None:
            state["input_path"] = str(path)
        if text is not None:
            state["input_text"] = text
        self.graph.invoke(state, cfg)
        result = self._summary(thread_id)
        if result["status"] == "waiting_for_review":
            q = self._load_queue()
            q[thread_id] = {
                "thread_id": thread_id,
                "queued_at": dt.datetime.now().isoformat(timespec="seconds"),
                "input": str(path) if path else "(text)",
                "document_number": (result["invoice"] or {}).get("document_number"),
                "violations": result["violations"],
                "guidelines": result["guidelines"],
                "unmapped": result["unmapped"],
                "explanation": result["explanation"],
            }
            self._save_queue(q)
        return result

    def resume(self, thread_id: str, decision: str, reason: str = "", reviewer: str = "担当者",
               mappings: dict[str, str] | None = None, date: str | None = None) -> dict[str, Any]:
        answer = {"decision": decision, "reason": reason, "reviewer": reviewer,
                  "mappings": mappings or {}, "date": date or dt.date.today().isoformat()}
        self.graph.invoke(Command(resume=answer), {"configurable": {"thread_id": thread_id}})
        q = self._load_queue()
        q.pop(thread_id, None)
        self._save_queue(q)
        return self._summary(thread_id)
