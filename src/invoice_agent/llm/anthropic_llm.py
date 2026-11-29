"""Anthropic API を使う実 LLM。ANTHROPIC_API_KEY（または ant auth login のプロファイル）で認証する。

課金が発生するため、テストと評価では使わない（MockLLM を使う）。
"""

from __future__ import annotations

import json
import os
from typing import Any

import yaml
from pydantic import BaseModel, Field

from .base import ExtractedInvoice, MappingSuggestion, extraction_model

DEFAULT_MODEL = "claude-opus-5-5"


class _MinedCandidate(BaseModel):
    quote: str = Field(description="根拠になった原文の一文（そのまま引用）")
    page: int | None = Field(default=None, description="ページ番号（'--- p.N ---' の区切りから）。会議録なら null")
    rule_yaml: str = Field(description="ルール1件（または guideline 1件）の YAML。id と source は書かない")


class _MinedList(BaseModel):
    candidates: list[_MinedCandidate]


class _ReviewCandidate(BaseModel):
    kind: str = Field(description="rule または vocab")
    rule_yaml: str | None = Field(default=None, description="kind=rule のときのルール YAML（id と source は書かない）")
    concept: str | None = Field(default=None, description="kind=vocab のときの概念（例 charge:baf）")
    label: str | None = Field(default=None, description="kind=vocab のときに同義語として足す表記")


class _ReviewList(BaseModel):
    candidates: list[_ReviewCandidate]


def _rule_guide() -> str:
    """ルールの書き方の説明。書類の種類と root は domain.yaml から入れる。"""
    from .. import config

    classes = " / ".join([*config.TARGET_KINDS, config.TARGET_CLASS])
    roots = " / ".join(config.ROOTS)
    refs = " / ".join(config.REFERENCES)
    return f"""ルールの書き方（YAML、1件）:
- 判定ルール: name, applies_to（{classes}）,
  scope（supplier, product_category, valid_from, valid_to。任意）, check, on_violation（hold_for_review か warn）
- check はこの4種類のどれか1つだけ:
  compare: {{compare: <項目>, with: <項目>, tolerance_pct: 数値, tolerance_abs: 数値, direction: both|over|under}}
  required: {{required: [<項目>, ...]}}  （書類そのものの存在は {refs}）
  derive: {{derive: {{when: [<条件>...], then: <条件>}}}}  条件 = {{field, op(eq|ne|in|not_in|gt|gte|lt|lte|exists|not_exists), value | values | value_from}}
  match_count: {{match_count: {{left: <項目>, right: <項目>}}}}
- 既存ルールの一部だけを変えるときは overrides: <既存ルールID> と、変える項目（scope, check の一部）だけを書く
- 文章でしか書けない目安は _type: guideline とし name, applies_to, text, when を書く
- 項目は <root>.<slot> または <root>.<slot>[<費目>].amount の形。root は {roots}
- 4種類で表せない内容は無理にルールにせず、出力しない
"""


def _kinds() -> str:
    from .. import config

    return "、".join(f"{k}（{label}）" for k, label in config.TARGET_KINDS.items())


class AnthropicLLM:
    name = "anthropic"

    def __init__(self, model: str | None = None) -> None:
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model or os.environ.get("INVOICE_AGENT_MODEL", DEFAULT_MODEL)

    def _parse(self, system: str, user: str, schema: type[BaseModel], effort: str = "low") -> Any:
        resp = self.client.messages.parse(
            model=self.model,
            max_tokens=16000,
            system=system,
            output_config={"effort": effort},
            messages=[{"role": "user", "content": user}],
            output_format=schema,
        )
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise RuntimeError(f"LLM が応答を返しませんでした（stop_reason={resp.stop_reason}）")
        return resp.parsed_output

    def _text(self, system: str, user: str, effort: str = "low") -> str:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            output_config={"effort": effort},
            messages=[{"role": "user", "content": user}],
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError("LLM が応答を拒否しました")
        return "".join(b.text for b in resp.content if b.type == "text").strip()

    def extract_invoice(self, text: str) -> ExtractedInvoice:
        return self._parse(
            "あなたは業務書類の読み取り担当です。書類の記載を表記のまま抜き出します。"
            "記載のない項目は null にし、推測で埋めないでください。金額と数量は数値にします。"
            f"kind は次のどれかです: {_kinds()}",
            f"次の書類から項目を抜き出してください。\n\n{text}",
            extraction_model(),
        )

    def suggest_mapping(self, term: str, vocabulary: str, candidates: list[tuple[str, str]]) -> MappingSuggestion:
        listing = "\n".join(f"- {iri}: {label}" for iri, label in candidates)
        return self._parse(
            "あなたはこの業務の用語に詳しい担当者です。書類の表記が、辞書のどの概念に当たるかの候補を出します。"
            "自信がなければ candidate を null にしてください。最終的な対応付けは人が確認します。",
            f"辞書: {vocabulary}\n表記: {term}\n\n辞書の概念と表記:\n{listing}",
            MappingSuggestion,
        )

    def explain(self, invoice: dict[str, Any], findings: dict[str, Any]) -> str:
        return self._text(
            "あなたは経理担当者向けに照合結果を説明します。判定は既に決まっており、変えてはいけません。"
            "違反ごとにルールIDと出典（文書名・ページ、または会議と発言）を必ず書き、"
            "ガイドラインに該当するものは「推奨」として書きます。箇条書きで簡潔に。",
            "書類:\n" + json.dumps(invoice, ensure_ascii=False, default=str)
            + "\n\n照合結果:\n" + json.dumps(findings, ensure_ascii=False, default=str),
        )

    def mine_rules(self, text: str, source: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
        existing = json.dumps(context.get("rules", {}), ensure_ascii=False)
        res: _MinedList = self._parse(
            "あなたは社内規程と会議録から、書類照合のルール候補を抜き出します。" + _rule_guide()
            + "\n費目名は辞書の概念のローカル名（例 ocean_freight）で書きます。"
            + "\n取引先は辞書の表記で書きます: " + ", ".join(context.get("supplier_labels", [])[:50])
            + "\n費目: " + ", ".join(sorted(set(context.get("charge_labels", {}).values()))),
            f"出典: {json.dumps(source, ensure_ascii=False)}\n既存ルール: {existing}\n\n本文:\n{text}",
            _MinedList,
            effort="medium",
        )
        out = []
        for c in res.candidates:
            try:
                rule = yaml.safe_load(c.rule_yaml)
            except yaml.YAMLError:
                continue
            if isinstance(rule, list) and rule:
                rule = rule[0]
            if isinstance(rule, dict):
                out.append({"quote": c.quote, "page": c.page, "rule": rule})
        return out

    def rule_from_review(self, review: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
        res: _ReviewList = self._parse(
            "あなたは確認キューで人が下した判断から、次回以降に同じ判断を自動化するためのルール候補を作ります。"
            + _rule_guide() + "\n人が承認した違反は、既存ルールを overrides で狭く上書きする形にしてください。"
            "辞書にない費目を人が対応付けたときは kind=vocab を返します。候補がなければ空のリストを返します。",
            "人の判断:\n" + json.dumps(review, ensure_ascii=False, default=str)
            + "\n\n既存ルール:\n" + json.dumps(context.get("rules", {}), ensure_ascii=False),
            _ReviewList,
            effort="medium",
        )
        out: list[dict[str, Any]] = []
        for c in res.candidates:
            if c.kind == "vocab" and c.concept and c.label:
                out.append({"kind": "vocab", "concept": c.concept, "label": c.label})
            elif c.kind == "rule" and c.rule_yaml:
                try:
                    rule = yaml.safe_load(c.rule_yaml)
                except yaml.YAMLError:
                    continue
                if isinstance(rule, dict):
                    out.append({"kind": "rule", "rule": rule})
        return out
