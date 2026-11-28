from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal
from enum import Enum
from typing import (
    Any,
    ClassVar,
    Literal,
    Optional,
    Union
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.12.0"
version = "0.1.0"


class ConfiguredBaseModel(BaseModel):
    model_config = ConfigDict(
        serialize_by_alias = True,
        validate_by_name = True,
        validate_assignment = True,
        validate_default = True,
        extra = "forbid",
        arbitrary_types_allowed = True,
        use_enum_values = True,
        strict = False,
    )





class LinkMLMeta(RootModel):
    root: dict[str, Any] = {}
    model_config = ConfigDict(frozen=True)

    def __getattr__(self, key:str):
        return getattr(self.root, key)

    def __getitem__(self, key:str):
        return self.root[key]

    def __setitem__(self, key:str, value):
        self.root[key] = value

    def __contains__(self, key:str) -> bool:
        return key in self.root


linkml_meta = None

class Currency(str, Enum):
    JPY = "JPY"
    USD = "USD"
    EUR = "EUR"
    CNY = "CNY"


class Incoterms(str, Enum):
    EXW = "EXW"
    FCA = "FCA"
    FOB = "FOB"
    CFR = "CFR"
    CIF = "CIF"
    CPT = "CPT"
    CIP = "CIP"
    DAP = "DAP"
    DPU = "DPU"
    DDP = "DDP"



class Document(ConfiguredBaseModel):
    """
    取引書類の共通部分
    """
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""書類番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class Invoice(Document):
    """
    請求書（3種類の親クラス）
    """
    supplier: Optional[str] = Field(default=None, description="""正規化後の取引先（party:xxx）""")
    supplier_name_raw: Optional[str] = Field(default=None, description="""請求書に書かれた取引先名（正規化前）""")
    po_number: Optional[str] = Field(default=None)
    bl_number: Optional[str] = Field(default=None)
    contract_number: Optional[str] = Field(default=None)
    registration_number: Optional[str] = Field(default=None, description="""適格請求書発行事業者登録番号""")
    lines: Optional[list[InvoiceLine]] = Field(default=None)
    charge_totals: Optional[list[ChargeAmount]] = Field(default=None, description="""費目別合計（match ノードが明細から計算して付与）""")
    total_quantity: Optional[Decimal] = Field(default=None)
    matched_po: Optional[str] = Field(default=None)
    matched_bl: Optional[str] = Field(default=None)
    matched_contract: Optional[str] = Field(default=None)
    matched_declaration: Optional[str] = Field(default=None)
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""請求書番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class FreightInvoice(Invoice):
    """
    運賃請求書（船会社・フォワーダー）
    """
    containers: Optional[list[str]] = Field(default=None)
    gross_weight: Optional[Decimal] = Field(default=None, description="""総重量（kg）""")
    supplier: Optional[str] = Field(default=None, description="""正規化後の取引先（party:xxx）""")
    supplier_name_raw: Optional[str] = Field(default=None, description="""請求書に書かれた取引先名（正規化前）""")
    po_number: Optional[str] = Field(default=None)
    bl_number: Optional[str] = Field(default=None)
    contract_number: Optional[str] = Field(default=None)
    registration_number: Optional[str] = Field(default=None, description="""適格請求書発行事業者登録番号""")
    lines: Optional[list[InvoiceLine]] = Field(default=None)
    charge_totals: Optional[list[ChargeAmount]] = Field(default=None, description="""費目別合計（match ノードが明細から計算して付与）""")
    total_quantity: Optional[Decimal] = Field(default=None)
    matched_po: Optional[str] = Field(default=None)
    matched_bl: Optional[str] = Field(default=None)
    matched_contract: Optional[str] = Field(default=None)
    matched_declaration: Optional[str] = Field(default=None)
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""請求書番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class CommercialInvoice(Invoice):
    """
    商業請求書（輸出者）
    """
    incoterms: Optional[Incoterms] = Field(default=None)
    country_of_origin: Optional[str] = Field(default=None)
    product_category: Optional[str] = Field(default=None)
    supplier: Optional[str] = Field(default=None, description="""正規化後の取引先（party:xxx）""")
    supplier_name_raw: Optional[str] = Field(default=None, description="""請求書に書かれた取引先名（正規化前）""")
    po_number: Optional[str] = Field(default=None)
    bl_number: Optional[str] = Field(default=None)
    contract_number: Optional[str] = Field(default=None)
    registration_number: Optional[str] = Field(default=None, description="""適格請求書発行事業者登録番号""")
    lines: Optional[list[InvoiceLine]] = Field(default=None)
    charge_totals: Optional[list[ChargeAmount]] = Field(default=None, description="""費目別合計（match ノードが明細から計算して付与）""")
    total_quantity: Optional[Decimal] = Field(default=None)
    matched_po: Optional[str] = Field(default=None)
    matched_bl: Optional[str] = Field(default=None)
    matched_contract: Optional[str] = Field(default=None)
    matched_declaration: Optional[str] = Field(default=None)
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""請求書番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class CustomsBrokerInvoice(Invoice):
    """
    通関業者請求書
    """
    declaration_number: Optional[str] = Field(default=None)
    supplier: Optional[str] = Field(default=None, description="""正規化後の取引先（party:xxx）""")
    supplier_name_raw: Optional[str] = Field(default=None, description="""請求書に書かれた取引先名（正規化前）""")
    po_number: Optional[str] = Field(default=None)
    bl_number: Optional[str] = Field(default=None)
    contract_number: Optional[str] = Field(default=None)
    registration_number: Optional[str] = Field(default=None, description="""適格請求書発行事業者登録番号""")
    lines: Optional[list[InvoiceLine]] = Field(default=None)
    charge_totals: Optional[list[ChargeAmount]] = Field(default=None, description="""費目別合計（match ノードが明細から計算して付与）""")
    total_quantity: Optional[Decimal] = Field(default=None)
    matched_po: Optional[str] = Field(default=None)
    matched_bl: Optional[str] = Field(default=None)
    matched_contract: Optional[str] = Field(default=None)
    matched_declaration: Optional[str] = Field(default=None)
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""請求書番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class InvoiceLine(ConfiguredBaseModel):
    """
    請求明細
    """
    charge_type: Optional[str] = Field(default=None, description="""費目（SKOS charge:xxx）""")
    label_raw: Optional[str] = Field(default=None, description="""請求書に書かれた費目名（正規化前）""")
    quantity: Optional[Decimal] = Field(default=None)
    unit_price: Optional[Decimal] = Field(default=None)
    amount: Optional[Decimal] = Field(default=None)
    unmapped: Optional[bool] = Field(default=None)


class ChargeAmount(ConfiguredBaseModel):
    """
    費目ごとの合計（請求書の charge_totals、契約の rates で使う）
    """
    charge_type: Optional[str] = Field(default=None, description="""費目（SKOS charge:xxx）""")
    amount: Optional[Decimal] = Field(default=None)


class PurchaseOrder(Document):
    """
    発注
    """
    supplier: Optional[str] = Field(default=None, description="""正規化後の取引先（party:xxx）""")
    total_quantity: Optional[Decimal] = Field(default=None)
    contract_number: Optional[str] = Field(default=None)
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""書類番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class BillOfLading(Document):
    """
    船荷証券
    """
    containers: Optional[list[str]] = Field(default=None)
    gross_weight: Optional[Decimal] = Field(default=None, description="""総重量（kg）""")
    total_quantity: Optional[Decimal] = Field(default=None)
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""書類番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class Contract(Document):
    """
    取引契約・料金契約
    """
    supplier: Optional[str] = Field(default=None, description="""正規化後の取引先（party:xxx）""")
    incoterms: Optional[Incoterms] = Field(default=None)
    rates: Optional[list[ChargeAmount]] = Field(default=None, description="""契約単価""")
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""書類番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class ImportDeclaration(Document):
    """
    輸入申告（輸入許可通知書）
    """
    bl_number: Optional[str] = Field(default=None)
    duty_amount: Optional[Decimal] = Field(default=None)
    consumption_tax_amount: Optional[Decimal] = Field(default=None)
    id: str = Field(default=...)
    document_number: Optional[str] = Field(default=None, description="""書類番号""")
    document_date: Optional[date] = Field(default=None)
    currency: Optional[Currency] = Field(default=None)
    total_amount: Optional[Decimal] = Field(default=None)


class Supplier(ConfiguredBaseModel):
    """
    取引先（SKOS の party 概念と対応）
    """
    id: str = Field(default=...)
    name: Optional[str] = Field(default=None)


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Document.model_rebuild()
Invoice.model_rebuild()
FreightInvoice.model_rebuild()
CommercialInvoice.model_rebuild()
CustomsBrokerInvoice.model_rebuild()
InvoiceLine.model_rebuild()
ChargeAmount.model_rebuild()
PurchaseOrder.model_rebuild()
BillOfLading.model_rebuild()
Contract.model_rebuild()
ImportDeclaration.model_rebuild()
Supplier.model_rebuild()
