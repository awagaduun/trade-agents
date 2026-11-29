"""LLM の担当は4つに限る（CLAUDE.md の原則2）。

1. extract_invoice   請求書テキストからの抽出
2. suggest_mapping   費目・取引先の名寄せ候補の提示
3. explain           違反の説明文の作成
4. mine_rules        文書・会議録（および確認キューでの人の判断）からのルール候補の抽出

合否の判定はしない。判定は pySHACL が行う。
"""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field


class ExtractedLine(BaseModel):
    label_raw: str = Field(description="明細の費目名（請求書の表記のまま）")
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = None


class ExtractedInvoice(BaseModel):
    """判定対象の書類から読み取った値。正規化前（表記のまま）で返す。

    共通の項目だけを宣言し、業務ごとの項目（照合番号など）はオントロジーのスロット名で追加の項目として持つ。
    """

    model_config = ConfigDict(extra="allow")

    kind: str = Field(description="書類の種類（domain.yaml の target.kinds のどれか）")
    document_number: str | None = None
    document_date: str | None = Field(default=None, description="YYYY-MM-DD")
    supplier_name_raw: str | None = None
    currency_raw: str | None = None
    total_amount: float | None = None
    lines: list[ExtractedLine] = Field(default_factory=list)


def extraction_model() -> type[ExtractedInvoice]:
    """業務ごとの項目（オントロジーのスロット）を足した抽出用のモデル。実 LLM の構造化出力に使う。"""
    from pydantic import create_model

    from .. import config
    from ..compiler.paths import ontology

    sv = ontology()
    skip = {"id", "supplier", "currency", "lines", "charge_totals", "unmapped", *ExtractedInvoice.model_fields}
    skip |= {ref["link"] for ref in config.REFERENCES.values()}
    fields: dict[str, Any] = {}
    for kind in config.TARGET_KINDS or [config.TARGET_CLASS]:
        if kind not in sv.all_classes():
            continue
        for s in sv.class_induced_slots(kind):
            rng = s.range or "string"
            if s.name in skip or s.name in fields or rng in sv.all_classes():
                continue
            if s.multivalued:
                typ: Any = list[str]
                default: Any = Field(default_factory=list, description=s.description or s.name)
            else:
                typ = float | None if rng in ("decimal", "float", "integer") else str | None
                default = Field(default=None, description=s.description or s.name)
            fields[s.name] = (typ, default)
    return create_model("DomainExtraction", __base__=ExtractedInvoice, **fields)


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
