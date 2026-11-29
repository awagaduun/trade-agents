# テスト用の固定データ（sample-trade）

エンジン（src/）のテストが使う、貿易請求書照合のサンプル一式。リポジトリ直下のプロジェクト（domain.yaml・ontology/・rules/ など）とは独立しているので、
`make new-case` で直下のサンプルを消してもテストは動く。

- tests/conftest.py がこのフォルダを一時ディレクトリにコピーし、`INVOICE_AGENT_ROOT` をそこに向け、generated/ をその場で作る
- このフォルダのファイルはテストの前提なので、案件の作業では変えない（変えるとテストの期待値も変わる）
- 合成データの作り直し: `uv run python tests/fixtures/sample-trade/data/samples/generate.py`
