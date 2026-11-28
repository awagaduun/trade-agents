"""レビュー画面（Streamlit）。

    uv run streamlit run ui/review_app.py

タブ1「ルール候補」: rules/_candidates/ の候補を確認し、YAML を直して承認、または却下する。
                     承認すると rules/<target_file> に追記され、generated/ がコンパイルし直される。
タブ2「確認キュー」: エージェントが止めた請求書を確認し、承認・却下と理由を入れて再開する。
                     理由は learn ノードがルール候補にする。
タブ3「ルール一覧」: 現在有効なルールと出典。
"""

from __future__ import annotations

import streamlit as st
import yaml

from invoice_agent.candidates import approve_candidate, list_candidates, reject_candidate
from invoice_agent.compiler import RuleError, load_ruleset

st.set_page_config(page_title="請求書照合 レビュー", layout="wide")
st.title("請求書照合 レビュー")


@st.cache_resource
def get_runner():
    from invoice_agent.agent.runner import AgentRunner

    return AgentRunner()


def _cite(src: dict) -> str:
    if src.get("doc"):
        return f"{src['doc']} p.{src.get('page', '')}「{src.get('quote', '')}」"
    return f"{src.get('meeting', '')}「{src.get('quote', '')}」"


tab_c, tab_q, tab_r = st.tabs(["ルール候補", "確認キュー", "ルール一覧"])

with tab_c:
    cands = list_candidates()
    if not cands:
        st.info("候補はありません。`make mine` か、確認キューで判断すると候補が出ます。")
    for c in cands:
        title = c.data.get("name") or c.data.get("label") or ""
        with st.expander(f"{c.kind} {c.id}  {title}", expanded=False):
            src = c.data.get("source") or {}
            st.caption(f"出典: {_cite(src)}")
            if c.data.get("rationale"):
                st.caption(f"候補の理由: {c.data['rationale']}")
            text = st.text_area("YAML（直してから承認できます）", c.path.read_text(encoding="utf-8"),
                                height=280, key=f"y-{c.path.name}")
            col1, col2, col3 = st.columns([1, 1, 3])
            if col1.button("承認", key=f"a-{c.path.name}", type="primary"):
                try:
                    yaml.safe_load(text)
                    res = approve_candidate(c.path, text)
                    st.success(f"{res['id']} を {res['file']} に反映しました")
                    st.rerun()
                except (RuleError, yaml.YAMLError) as e:
                    st.error(f"反映できませんでした（rules/ は元のまま）: {e}")
            reason = col3.text_input("却下の理由", key=f"r-{c.path.name}")
            if col2.button("却下", key=f"x-{c.path.name}"):
                reject_candidate(c.path, reason)
                st.rerun()

with tab_q:
    runner = get_runner()
    queue = runner.queue()
    if not queue:
        st.info("確認待ちの請求書はありません。`uv run invoice-agent process <請求書>` で投入できます。")
    for item in queue:
        with st.expander(f"{item['document_number']}  違反 {item['violations']}  "
                         f"推奨 {item['guidelines']}  未登録 {item['unmapped']}", expanded=True):
            st.text(item.get("explanation") or "")
            reason = st.text_area("判断の理由（ルール候補の出典になります）", key=f"q-{item['thread_id']}")
            reviewer = st.text_input("確認者", "担当者", key=f"w-{item['thread_id']}")
            mappings = {}
            for term in item.get("unmapped", []):
                v = st.text_input(f"「{term}」の対応付け（例 charge:misc、空なら候補を採用しない）",
                                  key=f"m-{item['thread_id']}-{term}")
                if v:
                    mappings[term] = v
            c1, c2 = st.columns(2)
            if c1.button("承認して登録", key=f"qa-{item['thread_id']}", type="primary"):
                res = runner.resume(item["thread_id"], "approve", reason, reviewer, mappings)
                st.success(f"登録: {res['registration']}  候補: {res['candidates']}")
            if c2.button("却下", key=f"qx-{item['thread_id']}"):
                res = runner.resume(item["thread_id"], "reject", reason, reviewer, mappings)
                st.warning("却下しました")

with tab_r:
    try:
        rs = load_ruleset()
    except RuleError as e:
        st.error(str(e))
    else:
        st.dataframe(
            [{"ID": r.id, "名前": r.name, "対象": r.applies_to, "種類": r.kind, "上書き元": r.overrides or "",
              "範囲": r.scope, "出典": _cite(r.source)} for r in rs.rules],
            use_container_width=True,
        )
        st.subheader("ガイドライン（判定には使わない）")
        st.dataframe([{"ID": g.id, "名前": g.name, "内容": g.text, "出典": _cite(g.source)} for g in rs.guidelines],
                     use_container_width=True)
