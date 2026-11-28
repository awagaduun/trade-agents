"""learn: 確認キューでの人の判断と理由を、ルール候補YAMLとして rules/_candidates/ に書き出す。

候補を出すのは LLM（担当4: ルール候補の抽出）。rules/ への反映は人がレビュー画面で承認したときだけ。
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from ...candidates import write_rule_candidate, write_vocab_candidate
from ..deps import AgentDeps
from ..state import InvoiceState


def learn(state: InvoiceState, deps: AgentDeps) -> dict[str, Any]:
    review = state.get("review")
    if not review or deps.dry_run:
        return {}
    inv = state["invoice"]
    findings = state["findings"]
    date = review.get("date") or dt.date.today().isoformat()
    reviewer = review.get("reviewer") or "担当者"
    sup = inv.get("supplier")
    context = {"rules": deps.rule_index["rules"]}
    payload = {
        "decision": review["decision"],
        "reason": review.get("reason", ""),
        "mappings": review.get("mappings") or {},
        "supplier_label": deps.vocab["supplier"].pref.get(sup) if sup else None,
        "invoice_date": inv.get("document_date"),
        "invoice_kind": inv.get("kind"),
        "violations": [
            {"rule_id": v["rule_id"], "value": v.get("value"), "values": v.get("values")}
            for v in findings.get("violations", [])
        ],
        "unmapped": findings.get("unmapped", []),
    }
    try:
        proposals = deps.llm.rule_from_review(payload, context)
    except Exception as e:
        return {"errors": [*state.get("errors", []), f"learn: 候補の作成に失敗しました: {e}"]}
    source = {"meeting": f"確認キュー判断 {date} {reviewer}（{inv.get('document_number')}）",
              "quote": review.get("reason") or "（理由の記載なし）"}
    written, errors = [], []
    for p in proposals:
        if p.get("kind") == "vocab":
            written.append(str(write_vocab_candidate(
                p["concept"], p["label"], source, f"{inv.get('document_number')} の確認で人が対応付けた",
                deps.candidates_dir,
            )))
            continue
        path, errs = write_rule_candidate(
            p["rule"], source, f"{inv.get('document_number')} を人が{review['decision']}した判断から",
            cand_dir=deps.candidates_dir, origin="review",
        )
        if path:
            written.append(str(path))
        errors += errs
    out: dict[str, Any] = {"candidates": written}
    if errors:
        out["errors"] = [*state.get("errors", []), *errors]
    return out
