"""レビュー画面が例外なく描画でき、サイドバーから請求書を処理できる（Streamlit AppTest）。"""

from streamlit.testing.v1 import AppTest

from conftest import REPO
from invoice_agent import config


def _app(tmp_path, monkeypatch) -> AppTest:
    monkeypatch.setattr(config, "RUNTIME", tmp_path / "rt")
    monkeypatch.setenv("INVOICE_AGENT_RUNTIME", str(tmp_path / "rt"))
    at = AppTest.from_file(str(REPO / "ui" / "review_app.py"), default_timeout=180)
    at.run()
    return at


def test_review_app_renders(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch)
    assert not at.exception
    assert [t.label for t in at.tabs] == ["確認キュー", "ルール候補", "ルール一覧", "登録済み"]


def test_process_samples_from_sidebar(tmp_path, monkeypatch):
    at = _app(tmp_path, monkeypatch)
    at.sidebar.multiselect[0].set_value(["F01", "F03"])
    at.sidebar.button[0].click()
    at.run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "INV-F01** → 自動登録" in text and "INV-F03** → 確認キューへ" in text
