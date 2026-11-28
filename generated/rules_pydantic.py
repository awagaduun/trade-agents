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
version = "None"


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

class OnViolation(str, Enum):
    hold_for_review = "hold_for_review"
    """
    人の確認キューに回す
    """
    warn = "warn"
    """
    警告のみ（自動登録は止めない）
    """


class RuleStatus(str, Enum):
    active = "active"
    candidate = "candidate"


class Direction(str, Enum):
    both = "both"
    """
    差の絶対値で判定
    """
    over = "over"
    """
    compare が with を上回ったときだけ違反
    """
    under = "under"
    """
    compare が with を下回ったときだけ違反
    """


class Operator(str, Enum):
    eq = "eq"
    ne = "ne"
    in_ = "in"
    not_in = "not_in"
    gt = "gt"
    gte = "gte"
    lt = "lt"
    lte = "lte"
    exists = "exists"
    not_exists = "not_exists"



class Rule(ConfiguredBaseModel):
    """
    判定ルール1件
    """
    id: str = Field(default=...)
    name: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    applies_to: Optional[str] = Field(default=None, description="""オントロジーのクラス名（FreightInvoice など）""")
    scope: Optional[Scope] = Field(default=None)
    check: Optional[Check] = Field(default=None)
    on_violation: Optional[OnViolation] = Field(default=None)
    source: Source = Field(default=...)
    overrides: Optional[str] = Field(default=None, description="""上書きするルールのID""")
    status: Optional[RuleStatus] = Field(default=None)
    target_file: Optional[str] = Field(default=None, description="""候補を承認したときに追記する rules/ 配下のファイル名""")
    rationale: Optional[str] = Field(default=None, description="""候補を出した理由（rule_miner / learn が書く）""")

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^R-[A-Z]+-[0-9]{3}(-[A-Z0-9]+)?$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v


class Guideline(ConfiguredBaseModel):
    """
    文章でしか書けない判断の目安。判定（合否）には使わず、該当したら「推奨」として人の確認に回す
    """
    id: str = Field(default=...)
    name: Optional[str] = Field(default=None)
    text: str = Field(default=...)
    applies_to: Optional[str] = Field(default=None, description="""オントロジーのクラス名（FreightInvoice など）""")
    when: Optional[list[Condition]] = Field(default=None)
    source: Source = Field(default=...)

    @field_validator('id')
    def pattern_id(cls, v):
        pattern=re.compile(r"^G-[0-9]{3}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid id format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid id format: {v}"
            raise ValueError(err_msg)
        return v


class Scope(ConfiguredBaseModel):
    """
    適用範囲。書かない項目は「すべて」
    """
    supplier: Optional[str] = Field(default=None, description="""取引先の prefLabel か notation。\"*\" は全取引先""")
    product_category: Optional[str] = Field(default=None)
    valid_from: Optional[date] = Field(default=None)
    valid_to: Optional[date] = Field(default=None)


class Check(ConfiguredBaseModel):
    """
    判定内容。compare / required / derive / match_count のどれか1つを書く。 overrides 付きのルールでは、上書きしたい項目だけを書けばよい（例：tolerance_pct だけ）。
    """
    compare: Optional[str] = Field(default=None, description="""比べる項目（例 invoice.total_amount）""")
    with_: Optional[str] = Field(default=None, alias="with", description="""比べる相手（例 po.total_amount）""")
    tolerance_pct: Optional[float] = Field(default=None, ge=0)
    tolerance_abs: Optional[float] = Field(default=None, ge=0)
    direction: Optional[Direction] = Field(default=None)
    required: Optional[list[str]] = Field(default=None, description="""必須の項目（例 invoice.document_number）または書類（例 po）""")
    derive: Optional[Derive] = Field(default=None)
    match_count: Optional[MatchCount] = Field(default=None)


class Derive(ConfiguredBaseModel):
    """
    導出ルール。when の条件がすべて成り立つとき、then が成り立たなければ違反
    """
    when: Optional[list[Condition]] = Field(default=None)
    then: Optional[Condition] = Field(default=None)


class MatchCount(ConfiguredBaseModel):
    """
    left と right の値の集合（件数と値）が一致しなければ違反
    """
    left: Optional[str] = Field(default=None)
    right: Optional[str] = Field(default=None)


class Condition(ConfiguredBaseModel):
    field: str = Field(default=...)
    op: Operator = Field(default=...)
    value: Optional[Any] = Field(default=None)
    values: Optional[list[Any]] = Field(default=None)
    value_from: Optional[str] = Field(default=None, description="""比較相手を別の項目から取る（例 contract.incoterms）""")


class Source(ConfiguredBaseModel):
    """
    出典。文書（doc + page）か会議（meeting）のどちらかと、引用（quote）が必須
    """
    doc: Optional[str] = Field(default=None)
    page: Optional[int] = Field(default=None)
    section: Optional[str] = Field(default=None)
    meeting: Optional[str] = Field(default=None)
    quote: str = Field(default=...)


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Rule.model_rebuild()
Guideline.model_rebuild()
Scope.model_rebuild()
Check.model_rebuild()
Derive.model_rebuild()
MatchCount.model_rebuild()
Condition.model_rebuild()
Source.model_rebuild()
