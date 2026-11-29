---
name: adopt-4-eval
description: 導入手順の4番目。ルールを書く前に、正解付きの過去実績から評価ケース（eval/cases/）を用意し、ルール化する判断ごとに「違反になるケース」があるかをトレース表で確かめる。「評価セットを作って」「評価ケースを足して」で使う。
---

# adopt-4 評価セットを先に作る

引数: `<案件名>`。前提: adopt-3 のゲートを通っている。

ルールより先に評価を作る。評価の期待値は**人が実際に下した判定**であり、実装やルールに合わせて変えてはいけない。

## 手順

1. `scope.yaml` の `history` を読む
2. 過去実績1件ごとに評価ケースを作る

   ```yaml
   # eval/cases/<ID>.yaml
   id: F03
   description: 金額差2.0%（許容1%超過）
   input: data/samples/invoices/F03.txt       # 実案件では data/private/ 配下。リポジトリには合成データだけを置く
   expected:
     decision: hold_for_review                 # 人の判定
     violations: [R-TOL-001]                   # 人が挙げた理由に当たるルールID。まだ無いルールなら空にして description に理由を書く
     guidelines: []
     unmapped: []
   ```

   - 照合相手の書類（JSON）が要るなら、`domain.yaml` の `reference_data` の下（`references` の `dir`）に合成データを足す。実データは入れない
   - 判定対象の書類はモック LLM が読める「表記: 値」の形（表記は `domain.yaml` の `labels`、明細は `--- 明細` から `---` の間に「区分 | 数量 | 単価 | 金額」）で合成する
3. トレース表で穴を探す

   ```bash
   uv run python scripts/adopt/adopt_tools.py trace adoption/<案件名>
   ```

   `trace.md` の「違反になる評価ケース」が `-` の判断（ルール化するもの）について、違反になるケースと、違反にならない境界のケース（許容差ちょうど など）を足す。合成で作る場合は description に「合成」と書く
4. `make eval` を実行する。ルールがまだ無い判断のケースは一致しなくてよい（今の一致率を記録しておく）

## ゲート

`expressible_as` が compare / required / derive / match_count / override の判断すべてに、違反になる評価ケースが1件以上ある。

## 完了

`loop/journal.md` に「ケース数・今の一致率・ルール待ちのケース」を記録してコミットする。ベースラインは下がるのでここでは更新しない（`make eval` の比較が失敗する場合は journal に理由を書き、人に確認する）。
