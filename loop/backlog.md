# Backlog（優先順。1タスク＝1周で終わる大きさ）

`/loop` は「未着手」の先頭から1つずつ取る。終わったら「完了」に移し、コミットを書く。

## 未着手

### M1 オントロジーと合成データ
- [ ] M1-1 `ontology/trade.yaml`（Invoice 3種、PurchaseOrder、BillOfLading、Contract、ImportDeclaration、ChargeAmount、Currency、Incoterms）と `make gen`（OWL / SHACL / Pydantic）
- [ ] M1-2 `vocab/charge_types.skos.ttl`（O/F・Ocean Freight・海上運賃 など）と取引先・通貨の辞書、名寄せのテスト
- [ ] M1-3 合成データ生成スクリプト：発注・B/L・契約・輸入申告と請求書3種×10件
- [ ] M1-4 サンプルが LinkML スキーマと生成 SHACL を通るテスト

### M2 ルールコンパイラと判定
- [ ] M2-1 `rules/_schema.yaml`（LinkML）とルールの読み込み・スキーマ検証・出典必須チェック
- [ ] M2-2 コンパイラ：compare / required を SHACL-SPARQL に
- [ ] M2-3 コンパイラ：derive / match_count、scope（取引先・期間・品目）と overrides の解決
- [ ] M2-4 ルール20件（tolerance / required / incoterms / matching）とガイドライン
- [ ] M2-5 評価ケース30件と `eval/run_eval.py` の指標、ベースライン（一致率90%以上）

### M3 エージェント
- [ ] M3-1 LLM の差し替え口（mock / anthropic）と extract・normalize
- [ ] M3-2 match（Oxigraph から参照書類）と validate（pySHACL、違反にルールIDと出典）
- [ ] M3-3 explain・route・ERP モック・register
- [ ] M3-4 確認キュー（interrupt + SQLite チェックポイント）と CLI

### M4 ルール候補
- [ ] M4-1 learn：確認キューの判断と理由 → `rules/_candidates/`
- [ ] M4-2 rule_miner：規程1本・会議録2本 → 候補（出典付き、重複は書かない）
- [ ] M4-3 候補の承認・却下（rules/ に追記、コンパイル失敗時は元に戻す）とレビュー画面（Streamlit）

### M5 ルール追加でコード変更不要の実証
- [ ] M5-1 新しい請求パターンの評価ケースを足し、ルールYAMLの追加だけで一致させる（src/ の差分ゼロ）

## 完了
