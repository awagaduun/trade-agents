"""extract: 請求書（PDF・テキスト・JSON）から値を抜き出す。担当は LLM。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..deps import AgentDeps
from ..state import InvoiceState


def read_document(path: Path) -> str:
    """PDF は Docling でテキスト化する（pip install 'invoice-agent[pdf]'）。それ以外はテキストとして読む。"""
    if path.suffix.lower() == ".pdf":
        try:
            from docling.document_converter import DocumentConverter
        except ImportError as e:  # pragma: no cover - 任意依存
            raise RuntimeError("PDF の読み取りには Docling が必要です: uv sync --extra pdf") from e
        return DocumentConverter().convert(str(path)).document.export_to_markdown()
    return path.read_text(encoding="utf-8")


def extract(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    text = state.get("input_text")
    path = state.get("input_path")
    if text is None and path:
        p = Path(path)
        if p.suffix.lower() == ".json":
            # 構造化済みの入力（ERP 連携などを想定）は LLM を通さない
            return {"extracted": json.loads(p.read_text(encoding="utf-8"))}
        text = read_document(p)
    if not text:
        return {"errors": ["入力が空です"], "extracted": {}}
    extracted = deps.llm.extract_invoice(text)
    return {"input_text": text, "extracted": extracted.model_dump()}
