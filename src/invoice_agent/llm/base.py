"""LLM の担当は4つに限る（CLAUDE.md の原則2）。

1. extract_invoice   請求書テキストからの抽出
2. suggest_mapping   費目・取引先の名寄せ候補の提示
3. explain           違反の説明文の作成
4. mine_rules        文書・会議録（および確認キューでの人の判断）からのルール候補の抽出

合否の判定はしない。判定は pySHACL が行う。
"""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, Field


class ExtractedLine(BaseModel):
    label_raw: str = Field(description="明細の費目名（請求書の表記のまま）")
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = None


class ExtractedInvoice(BaseModel):
    """請求書から読み取った値。正規化前（表記のまま）で返す。"""

    kind: str = Field(description="FreightInvoice / CommercialInvoice / CustomsBrokerInvoice のどれか")
    document_number: str | None = None
    document_date: str | None = Field(default=None, description="YYYY-MM-DD")
    supplier_name_raw: str | None = None
    currency_raw: str | None = None
    po_number: str | None = None
    bl_number: str | None = None
    contract_number: str | None = None
    declaration_number: str | None = None
    registration_number: str | None = None
    incoterms: str | None = None
    country_of_origin: str | None = None
    product_category: str | None = None
    containers: list[str] = Field(default_factory=list)
    gross_weight: float | None = None
    total_quantity: float | None = None
    total_amount: float | None = None
    lines: list[ExtractedLine] = Field(default_factory=list)


class MappingSuggestion(BaseModel):
    candidate: str | None = Field(description="候補の概念（例 charge:baf）。候補がなければ null")
    confidence: float = Field(ge=0, le=1)
    reason: str


class LLM(Protocol):
    name: str

    def extract_invoice(self, text: str) -> ExtractedInvoice: ...

    def suggest_mapping(self, term: str, vocabulary: str, candidates: list[tuple[str, str]]) -> MappingSuggestion: ...

    def explain(self, invoice: dict[str, Any], findings: dict[str, Any]) -> str: ...

    def mine_rules(self, text: str, source: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]: ...

    def rule_from_review(self, review: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]: ...
