# Backlog（優先順。1タスク＝1周で終わる大きさ）

`/loop` は「未着手」の先頭から1つずつ取る。終わったら「完了」に移し、コミットを書く。

## 未着手

### M5 ルール追加でコード変更不要の実証


### 次の改善（M5 の後）
- [ ] N-1 確認キュー → learn → 承認 → 再評価までを1本の end-to-end テストにする（人の判断がルールになって次回は自動で通る）
- [ ] N-2 Docling で実 PDF（合成）を読む評価ケースを1件足す（`uv sync --extra pdf`。依存が大きいので CI では任意）
- [ ] N-3 二重請求の検知：ERP 登録済みの請求を KG に入れ、required / derive で表せるか試す（表せなければ人に相談）
- [ ] N-4 明細単位の照合（発注明細と請求明細の単価）。今は合計と費目別合計だけ
- [ ] N-6 評価ケースの期待値に「まだ無いルールの ID」を書く運用をやめるか決める（候補の採番が変わるとケースを直すことになる。ルールの name で照合する案など）→ 人の判断
- [ ] A-2 frame.md の人の判断4件（国内事業者・根拠の見つからないルール12件・CIF/CFR等の範囲・A社の開始日）の回答を反映する → 人の判断待ち
- [ ] N-5 日次レポートを `loop/report_template.md` から自動で下書きするスクリプト

## 完了
- [x] G-3 make new-case（サンプルを消して新しい案件のひな形にする）
- [x] G-4 新しい案件の始め方を README・CLAUDE.md・skill に書いた
- [x] G-1 業務固有の設定を domain.yaml に出す
- [x] G-2（N-7 を含む）テストを tests/fixtures/sample-trade に切り離す
- [x] A-1 導入スキルを sample-trade に当てはめた（再現率 15/16、根拠の見つからない既存ルール 12件、評価ケース F13 追加）
- [x] 導入スキル adopt / adopt-1〜6 と scripts/adopt/adopt_tools.py
- [x] M5-2 新パターン「架空海運B 2026-12-01 以降は2%まで許容」：評価ケース F11（許容内）と F12（超過）を足す → 会議録から出た上書き候補を承認するだけで一致させる（R-TOL-001-B を承認）
- [x] M5-1 新パターン「通関業者の配送料が契約単価を超過」：評価ケース K11 を足す → 規程から出た候補（配送料の上限）を承認するだけで一致させる。src/ の差分ゼロ（R-TOL-008 を承認）
- [x] M1-1 `ontology/trade.yaml`（Invoice 3種、PurchaseOrder、BillOfLading、Contract、ImportDeclaration、ChargeAmount、Currency、Incoterms）と `make gen`（OWL / SHACL / Pydantic）（bootstrap コミット）
- [x] M1-2 `vocab/charge_types.skos.ttl`（O/F・Ocean Freight・海上運賃 など）と取引先・通貨の辞書、名寄せのテスト（bootstrap コミット）
- [x] M1-3 合成データ生成スクリプト：発注・B/L・契約・輸入申告と請求書3種×10件（bootstrap コミット）
- [x] M1-4 サンプルが LinkML スキーマと生成 SHACL を通るテスト（bootstrap コミット）
- [x] M2-1 `rules/_schema.yaml`（LinkML）とルールの読み込み・スキーマ検証・出典必須チェック（bootstrap コミット）
- [x] M2-2 コンパイラ：compare / required を SHACL-SPARQL に（bootstrap コミット）
- [x] M2-3 コンパイラ：derive / match_count、scope（取引先・期間・品目）と overrides の解決（bootstrap コミット）
- [x] M2-4 ルール20件（tolerance / required / incoterms / matching）とガイドライン（bootstrap コミット）
- [x] M2-5 評価ケース30件と `eval/run_eval.py` の指標、ベースライン（一致率90%以上）（bootstrap コミット）
- [x] M3-1 LLM の差し替え口（mock / anthropic）と extract・normalize（bootstrap コミット）
- [x] M3-2 match（Oxigraph から参照書類）と validate（pySHACL、違反にルールIDと出典）（bootstrap コミット）
- [x] M3-3 explain・route・ERP モック・register（bootstrap コミット）
- [x] M3-4 確認キュー（interrupt + SQLite チェックポイント）と CLI（bootstrap コミット）
- [x] M4-1 learn：確認キューの判断と理由 → `rules/_candidates/`（bootstrap コミット）
- [x] M4-2 rule_miner：規程1本・会議録2本 → 候補（出典付き、重複は書かない）（bootstrap コミット）
- [x] M4-3 候補の承認・却下（rules/ に追記、コンパイル失敗時は元に戻す）とレビュー画面（Streamlit）（bootstrap コミット）
- [x] M0 リポジトリとループの土台（00fd6ac）
