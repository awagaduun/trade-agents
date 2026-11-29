"""レビュー画面（Streamlit）。

    uv run streamlit run ui/review_app.py

Streamlit Community Cloud ではこのファイルをエントリポイントに指定する（docs/deploy_streamlit_cloud.md）。

サイドバー         : サンプル請求書や貼り付けた請求書を処理する、規程・会議録からルール候補を出す
タブ「確認キュー」 : エージェントが止めた請求書を確認し、承認・却下と理由を入れて再開する。
                     理由は learn ノードがルール候補にする
タブ「ルール候補」 : rules/_candidates/ の候補を確認し、YAML を直して承認、または却下する。
                     承認すると rules/<target_file> に追記され、generated/ がコンパイルし直される
タブ「ルール一覧」 : 現在有効なルールと出典
タブ「登録済み」   : ERP モックに登録された請求
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]


def _bootstrap() -> None:
    """パッケージが入っていない環境（Community Cloud など）でも動くようにする。invoice_agent を読む前に呼ぶ。"""
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    # secrets（.streamlit/secrets.toml / Cloud の Secrets 設定）を環境変数に写す
    try:
        for key in ("ANTHROPIC_API_KEY", "INVOICE_AGENT_LLM", "INVOICE_AGENT_MODEL"):
            if key in st.secrets and not os.environ.get(key):
                os.environ[key] = str(st.secrets[key])
    except Exception:  # secrets ファイルがなければ何もしない
        pass
    # 公開した画面から意図せず課金 API を呼ばないよう、明示しない限りモック LLM を使う
    os.environ.setdefault("INVOICE_AGENT_LLM", "mock")
    # 実行時データの置き場所。リポジトリ内に書けなければ一時ディレクトリを使う
    if not os.environ.get("INVOICE_AGENT_RUNTIME"):
        runtime = ROOT / "data" / "runtime"
        try:
            runtime.mkdir(parents=True, exist_ok=True)
            probe = runtime / ".write_test"
            probe.write_text("ok")
            probe.unlink()
        except OSError:
            runtime = Path(tempfile.gettempdir()) / "invoice-agent-runtime"
        os.environ["INVOICE_AGENT_RUNTIME"] = str(runtime)


_bootstrap()

import yaml  # noqa: E402

from invoice_agent import config  # noqa: E402
from invoice_agent.candidates import approve_candidate, list_candidates, reject_candidate  # noqa: E402
from invoice_agent.compiler import RuleError, load_ruleset  # noqa: E402

DEMO_DOCS = [
    config.SAMPLES / "docs" / "支払規程_v3.txt",
    config.SAMPLES / "meetings" / "2026-10-15_定例.txt",
    config.SAMPLES / "meetings" / "2026-11-20_定例.txt",
]
DEFAULT_SAMPLES = ["F01", "F03", "F09", "F10", "C04", "K03"]

st.set_page_config(page_title="請求書照合 レビュー", layout="wide")
st.title("請求書照合 レビュー")


@st.cache_resource
def get_runner():
    from invoice_agent.agent.runner import AgentRunner

    return AgentRunner()


def refresh_runner() -> None:
    """ルールを承認したら、エージェントが読み込んだシェイプを作り直す。"""
    st.cache_resource.clear()


def _cite(src: dict) -> str:
    if src.get("doc"):
        return f"{src['doc']} p.{src.get('page', '')}「{src.get('quote', '')}」"
    return f"{src.get('meeting', '')}「{src.get('quote', '')}」"


def _show_result(res: dict) -> None:
    inv = res.get("invoice") or {}
    label = "自動登録" if res["decision"] == "auto_register" else "確認キューへ"
    st.markdown(f"**{inv.get('document_number', '(番号なし)')}** → {label}")
    st.text(res.get("explanation") or "")


runner = get_runner()

# サイドバー: 試すための操作 ------------------------------------------------------
with st.sidebar:
    st.header("試す")
    st.caption(f"LLM: {runner.deps.llm.name}（判定は pySHACL。LLM は抽出・名寄せ候補・説明文・ルール候補だけ）")

    samples = sorted(p.stem for p in (config.SAMPLES / "invoices").glob("*.txt"))
    chosen = st.multiselect("サンプル請求書", samples, default=[s for s in DEFAULT_SAMPLES if s in samples])
    if st.button("選んだ請求書を処理", type="primary", disabled=not chosen):
        st.session_state["results"] = [runner.process(config.SAMPLES / "invoices" / f"{s}.txt") for s in chosen]

    with st.expander("請求書のテキストを貼り付けて処理"):
        f03 = config.SAMPLES / "invoices" / "F03.txt"
        default_text = f03.read_text(encoding="utf-8") if f03.exists() else ""
        text = st.text_area("請求書（サンプルの書式）", default_text, height=320)
        if st.button("この請求書を処理"):
            st.session_state["results"] = [runner.process(text=text)]

    if st.button("規程・会議録からルール候補を出す"):
        from invoice_agent.rule_miner import mine_file

        report = []
        for f in [d for d in DEMO_DOCS if d.exists()]:
            report += [{**r, "file": f.name} for r in mine_file(f, runner.deps.llm)]
        st.session_state["mined"] = report

    st.divider()
    if st.button("確認キューと登録をリセット"):
        shutil.rmtree(config.RUNTIME, ignore_errors=True)
        refresh_runner()
        st.session_state.pop("results", None)
        st.rerun()
    st.caption("承認したルールは rules/ に書かれます。Community Cloud では再起動すると元に戻ります。")

if st.session_state.get("results"):
    with st.container(border=True):
        st.subheader("処理結果")
        for res in st.session_state["results"]:
            _show_result(res)
if st.session_state.get("mined"):
    with st.container(border=True):
        st.subheader("ルール候補の抽出結果")
        for r in st.session_state["mined"]:
            what = {"written": "候補にした", "duplicate": f"既存ルール {r.get('of')} と同じ", "invalid": "スキーマ違反"}
            st.markdown(f"- `{r['file']}`「{r['quote']}」→ {what[r['status']]}")

tab_q, tab_c, tab_r, tab_e = st.tabs(["確認キュー", "ルール候補", "ルール一覧", "登録済み"])

with tab_q:
    queue = runner.queue()
    if not queue:
        st.info("確認待ちの請求書はありません。サイドバーで請求書を処理してください。")
    for item in queue:
        with st.expander(f"{item['document_number']}  違反 {item['violations']}  "
                         f"推奨 {item['guidelines']}  未登録 {item['unmapped']}", expanded=True):
            st.text(item.get("explanation") or "")
            tid = item["thread_id"]
            reason = st.text_area("判断の理由（ルール候補の出典になります）", key=f"q-{tid}")
            reviewer = st.text_input("確認者", "担当者", key=f"w-{tid}")
            mappings = {}
            for term in item.get("unmapped", []):
                v = st.text_input(f"「{term}」の対応付け（例 charge:misc。空なら候補を採用しない）", key=f"m-{tid}-{term}")
                if v:
                    mappings[term] = v
            c1, c2 = st.columns(2)
            if c1.button("承認して登録", key=f"qa-{tid}", type="primary"):
                res = runner.resume(tid, "approve", reason, reviewer, mappings)
                st.session_state["results"] = []
                st.success(f"登録: {res['registration']}　ルール候補: {[Path(p).name for p in res['candidates']]}")
            if c2.button("却下", key=f"qx-{tid}"):
                runner.resume(tid, "reject", reason, reviewer, mappings)
                st.warning("却下しました")

with tab_c:
    cands = list_candidates()
    if not cands:
        st.info("候補はありません。サイドバーの「規程・会議録からルール候補を出す」か、確認キューで判断すると候補が出ます。")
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
                    refresh_runner()
                    st.success(f"{res['id']} を {res['file']} に反映しました")
                    st.rerun()
                except (RuleError, yaml.YAMLError, OSError) as e:
                    st.error(f"反映できませんでした（rules/ は元のまま）: {e}")
            reason = col3.text_input("却下の理由", key=f"r-{c.path.name}")
            if col2.button("却下", key=f"x-{c.path.name}"):
                reject_candidate(c.path, reason)
                st.rerun()

with tab_r:
    try:
        rs = load_ruleset()
    except RuleError as e:
        st.error(str(e))
    else:
        st.dataframe(
            [{"ID": r.id, "名前": r.name, "対象": r.applies_to, "種類": r.kind, "上書き元": r.overrides or "",
              "範囲": str(r.scope or ""), "出典": _cite(r.source)} for r in rs.rules],
            width="stretch", hide_index=True,
        )
        st.subheader("ガイドライン（判定には使わない）")
        st.dataframe([{"ID": g.id, "名前": g.name, "内容": g.text, "出典": _cite(g.source)} for g in rs.guidelines],
                     width="stretch", hide_index=True)

with tab_e:
    rows = runner.deps.erp.list()
    if rows:
        st.dataframe(rows, width="stretch", hide_index=True)
    else:
        st.info("まだ登録はありません。")
