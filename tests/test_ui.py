"""レビュー画面が例外なく描画できる（Streamlit AppTest）。"""

from streamlit.testing.v1 import AppTest

from conftest import ROOT
from invoice_agent import config


def test_review_app_renders(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUNTIME", tmp_path / "rt")
    at = AppTest.from_file(str(ROOT / "ui" / "review_app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["ルール候補", "確認キュー", "ルール一覧"]
