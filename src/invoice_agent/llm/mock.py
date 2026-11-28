"""API キーなしで動く決定的なモック LLM。

テストと評価（eval/run_eval.py）は常にこれを使う。実 LLM の代わりに
・合成サンプルの体裁に合わせた正規表現での抽出
・difflib による名寄せ候補
・テンプレートでの説明文
・決まった言い回しのパターンからのルール候補抽出
を行う。精度の評価対象は判定（pySHACL）であり、モックの賢さではない。
"""

from __future__ import annotations

import difflib
import math
import re
from typing import Any

from .base import ExtractedInvoice, ExtractedLine, MappingSuggestion

_KIND = {"運賃請求書": "FreightInvoice", "商業請求書": "CommercialInvoice", "通関業者請求書": "CustomsBrokerInvoice"}
_HEAD = {
    "請求番号": "document_number",
    "請求日": "document_date",
    "請求元": "supplier_name_raw",
    "通貨": "currency_raw",
    "発注番号": "po_number",
    "B/L番号": "bl_number",
    "契約番号": "contract_number",
    "申告番号": "declaration_number",
    "登録番号": "registration_number",
    "インコタームズ": "incoterms",
    "原産国": "country_of_origin",
    "品目分類": "product_category",
    "総重量(kg)": "gross_weight",
    "数量合計": "total_quantity",
    "合計": "total_amount",
}
_NUMERIC = {"gross_weight", "total_quantity", "total_amount"}


def _num(s: str) -> float | None:
    s = s.replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


class MockLLM:
    name = "mock"

    # 1. 抽出 -----------------------------------------------------------------
    def extract_invoice(self, text: str) -> ExtractedInvoice:
        data: dict[str, Any] = {"kind": "FreightInvoice", "lines": [], "containers": []}
        in_lines = False
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("--- 明細"):
                in_lines = True
                continue
            if line == "---":
                in_lines = False
                continue
            if in_lines:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) == 4:
                    data["lines"].append(ExtractedLine(
                        label_raw=parts[0], quantity=_num(parts[1]), unit_price=_num(parts[2]), amount=_num(parts[3]),
                    ))
                continue
            key, sep, value = line.partition(":")
            if not sep:
                continue
            key, value = key.strip(), value.strip()
            if key == "種類":
                data["kind"] = _KIND.get(value, "FreightInvoice")
            elif key == "コンテナ":
                data["containers"] = [c.strip() for c in value.split(",") if c.strip()]
            elif key in _HEAD:
                field = _HEAD[key]
                data[field] = _num(value) if field in _NUMERIC else value
        return ExtractedInvoice(**data)

    # 2. 名寄せ候補 -------------------------------------------------------------
    def suggest_mapping(self, term: str, vocabulary: str, candidates: list[tuple[str, str]]) -> MappingSuggestion:
        best, score = None, 0.0
        for iri, label in candidates:
            r = difflib.SequenceMatcher(None, term.lower(), label.lower()).ratio()
            if r > score:
                best, score = iri, r
        if best is None or score < 0.4:
            return MappingSuggestion(candidate=None, confidence=0.0, reason=f"{vocabulary} に近い語が見つかりません")
        label = next(lab for iri, lab in candidates if iri == best)
        return MappingSuggestion(
            candidate=best, confidence=round(score, 2), reason=f"表記が「{label}」に近い（文字列類似度 {score:.2f}）",
        )

    # 3. 説明文 ---------------------------------------------------------------
    def explain(self, invoice: dict[str, Any], findings: dict[str, Any]) -> str:
        out: list[str] = []
        for v in findings.get("violations", []):
            out.append(f"【要確認】{v['name']}（{v['rule_id']}）: {v.get('value') or ''}。出典: {_cite(v['source'])}")
        for w in findings.get("warnings", []):
            out.append(f"【注意】{w['name']}（{w['rule_id']}）: {w.get('value') or ''}。出典: {_cite(w['source'])}")
        for g in findings.get("guidelines", []):
            out.append(f"【推奨】{g['name']}（{g['rule_id']}）: {g.get('text', '')}（出典: {_cite(g['source'])}）")
        for u in findings.get("unmapped", []):
            cand = u.get("candidate") or "候補なし"
            out.append(f"【辞書未登録】{u['field']}「{u['term']}」→ 候補 {cand}（確度 {u.get('confidence', 0):.2f}）")
        if not out:
            return "照合ルールに違反はありません。自動登録します。"
        return "\n".join(out)

    # 4. ルール候補 -------------------------------------------------------------
    def mine_rules(self, text: str, source: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
        out = []
        for sent in _sentences(text):
            cand = _mine_sentence(sent["text"], context)
            if cand:
                out.append({"quote": sent["text"], "page": sent.get("page"), "rule": cand})
        return out

    def rule_from_review(self, review: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
        if review.get("decision") != "approve":
            return []
        out: list[dict[str, Any]] = []
        supplier = review.get("supplier_label")
        for v in review.get("violations", []):
            rule = context["rules"].get(v["rule_id"], {})
            vals = v.get("values") or {}
            a, b = vals.get("compare"), vals.get("with")
            if rule.get("kind") != "compare" or a is None or not b or not supplier:
                continue
            pct = math.ceil(abs(a - b) / abs(b) * 1000) / 10
            base_id = rule.get("overrides") or v["rule_id"]
            out.append({
                "kind": "rule",
                "rule": {
                    "overrides": base_id,
                    "scope": {"supplier": supplier, "valid_from": review.get("invoice_date")},
                    "check": {"tolerance_pct": pct},
                },
            })
        for u in review.get("unmapped", []):
            chosen = (review.get("mappings") or {}).get(u["term"]) or u.get("candidate")
            if chosen and u["field"] == "charge_type":
                out.append({"kind": "vocab", "concept": chosen, "label": u["term"]})
        return out


def _cite(src: dict[str, Any]) -> str:
    if src.get("doc"):
        loc = f" p.{src['page']}" if src.get("page") is not None else f" {src.get('section', '')}"
        return f"{src['doc']}{loc}「{src['quote']}」"
    return f"{src.get('meeting')}「{src['quote']}」"


_PAGE_RE = re.compile(r"^-+\s*p\.?\s*(\d+)\s*-+$")


def _sentences(text: str) -> list[dict[str, Any]]:
    page = None
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        m = _PAGE_RE.match(line)
        if m:
            page = int(m.group(1))
            continue
        line = re.sub(r"^[-・*\d.()（）\s]+", "", line)
        line = re.sub(r"^[^:：]{1,12}[:：]\s*", "", line) if "：" in line[:14] or ":" in line[:14] else line
        for s in re.split(r"(?<=。)", line):
            s = s.strip().rstrip("。")
            if s:
                out.append({"text": s, "page": page})
    return out


_SUBJECT = {"運賃": "FreightInvoice", "商品代金": "CommercialInvoice"}
_P_TOL = re.compile(r"(?P<subj>運賃|商品代金)は発注額の±(?P<pct>[\d.]+)%以内")
_P_OVR = re.compile(
    r"(?P<sup>[^\s、。「」:：]+?)(?:社)?(?:の運賃)?は(?:(?P<y>\d{4})年(?P<m>\d{1,2})月(?P<d>\d{1,2})日から)?"
    r"[^。]*?(?P<pct>[\d.]+)%(?:まで許容|とする)"
)
_P_CAP = re.compile(r"(?P<who>通関業者の)?(?P<charge>[^\s、。の]+)は料金契約の単価を上限とする")
_P_GL = re.compile(r"(?P<charge>[^\s、。]+?)が(?P<where>運賃請求|請求書?)に含まれ(?:てい)?たら(?P<text>.+?望ましい)")


def _concept(label: str, context: dict[str, Any]) -> str | None:
    return context["charge_labels"].get(label.lower())


def _supplier(token: str, context: dict[str, Any]) -> str | None:
    labels = context["supplier_labels"]
    if token in labels:
        return token
    hits = sorted({lab for lab in labels if lab.endswith(token) and not lab.isascii()})
    return hits[0] if len(hits) == 1 else None


def _mine_sentence(s: str, context: dict[str, Any]) -> dict[str, Any] | None:
    m = _P_TOL.search(s)
    if m:
        subj = m.group("subj")
        return {
            "name": f"{subj}の金額許容差",
            "applies_to": _SUBJECT[subj],
            "check": {"compare": "invoice.total_amount", "with": "po.total_amount", "tolerance_pct": float(m.group("pct"))},
            "on_violation": "hold_for_review",
        }
    m = _P_CAP.search(s)
    if m:
        concept = _concept(m.group("charge"), context)
        if concept:
            local = concept.split(":")[1]
            return {
                "name": f"{m.group('charge')}は契約単価を超えない",
                "applies_to": "CustomsBrokerInvoice" if m.group("who") else "FreightInvoice",
                "check": {
                    "compare": f"invoice.charge_totals[{local}].amount",
                    "with": f"contract.rates[{local}].amount",
                    "tolerance_abs": 0,
                    "direction": "over",
                },
                "on_violation": "hold_for_review",
            }
    m = _P_GL.search(s)
    if m:
        concept = _concept(m.group("charge"), context)
        if concept:
            return {
                "_type": "guideline",
                "name": f"{m.group('charge')}の確認",
                "applies_to": "FreightInvoice" if m.group("where") == "運賃請求" else "Invoice",
                "text": s + "。",
                "when": [{"field": f"invoice.charge_totals[{concept.split(':')[1]}].amount", "op": "exists"}],
            }
    m = _P_OVR.search(s)
    if m and ("許容" in s or "許容差" in s):
        sup = _supplier(m.group("sup"), context)
        base = context.get("base_rule_for", {}).get("FreightInvoice")
        if sup and base:
            scope: dict[str, Any] = {"supplier": sup}
            if m.group("y"):
                scope["valid_from"] = f"{m.group('y')}-{int(m.group('m')):02d}-{int(m.group('d')):02d}"
            elif context.get("meeting_date"):
                scope["valid_from"] = context["meeting_date"]
            return {"overrides": base, "scope": scope, "check": {"tolerance_pct": float(m.group("pct"))}}
    return None
