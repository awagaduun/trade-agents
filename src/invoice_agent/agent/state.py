"""グラフの状態。チェックポイント（SQLite）に保存できるよう、JSON にできる値だけを持つ。"""

from __future__ import annotations

from typing import Any, TypedDict


class InvoiceState(TypedDict, total=False):
    input_path: str
    input_text: str
    extracted: dict[str, Any]
    invoice: dict[str, Any]          # 正規化後（オントロジーの Invoice 形）
    unmapped: list[dict[str, Any]]
    schema_errors: list[str]
    matched: dict[str, str | None]   # root → 書類 IRI
    data_graph: str                  # 検証に使った RDF（Turtle）
    findings: dict[str, Any]         # violations / warnings / guidelines / unmapped
    explanation: str
    decision: str                    # auto_register | hold_for_review
    review: dict[str, Any]           # 人の判断（approve / reject と理由）
    registration: dict[str, Any]
    candidates: list[str]            # learn が書き出したルール候補ファイル
    errors: list[str]
