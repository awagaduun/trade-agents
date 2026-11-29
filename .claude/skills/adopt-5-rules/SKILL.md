---
name: adopt-5-rules
description: 導入手順の5番目。判断カタログからルールYAMLの下書きを書き、既存ルールとの重複判定・スキーマ検証にかけ、新しいものだけを rules/_candidates/ に出す。承認は人が行い、承認後に評価する。「ルールを書いて」「ルール候補を出して」で使う。
---

# adopt-5 ルールの下書きと承認

引数: `<案件名>`。前提: adopt-4 のゲートを通っている。

## 手順

1. `rules/_schema.yaml` と既存の `rules/*.yaml` を読み、書き方を合わせる
2. 判断カタログのうち `expressible_as` が compare / required / derive / match_count / override / guideline の件について、`adoption/<案件名>/rule_drafts.yaml` に下書きを書く。**既存ルールがある判断（`rule_ref` あり）も書く**（AI が既存ルールを再現できるかの確認になる）

   ```yaml
   - catalog: J-005
     rule:
       name: 運賃請求の金額許容差
       applies_to: FreightInvoice
       check: {compare: invoice.total_amount, with: po.total_amount, tolerance_pct: 1.0}
       on_violation: hold_for_review
   - catalog: J-016                   # 例外は overrides で、変える項目だけを書く
     rule:
       overrides: R-TOL-001
       scope: {supplier: 架空海運A, valid_from: 2026-10-15}
       check: {tolerance_pct: 3.0}
   - catalog: J-004                   # 目安は guideline
     rule:
       _type: guideline
       name: 雑費の内訳確認
       applies_to: Invoice
       text: 雑費は内訳の確認が望ましい。
       when: [{field: "invoice.charge_totals[misc].amount", op: exists}]
   ```

   - `id` と `source` は書かない。出典はカタログの引用から自動で付き、ID は自動で採番される
3. 重複判定とスキーマ検証にかける（まず書き出さずに確認）

   ```bash
   uv run python scripts/adopt/adopt_tools.py draft-rules adoption/<案件名>
   ```

   - `duplicate`：既存ルールと同じ内容。書き出さない（再現できたということ）
   - `new`：新しい候補。カタログと原文を読み直し、本当に新しい判断か確かめる。既存ルールと**少しだけ違う**なら、どちらが正しいかを人に聞く（勝手に既存ルールを直さない）
   - `invalid`：スキーマ違反。下書きを直す
4. 新しい候補だけを書き出す

   ```bash
   uv run python scripts/adopt/adopt_tools.py draft-rules adoption/<案件名> --write
   uv run invoice-agent candidates
   ```

5. **人に承認を頼む**。承認は `uv run invoice-agent approve rules/_candidates/<ファイル>` かレビュー画面（`make review-ui`）で人が行う。あなたは承認しない
6. 承認後に `make eval` と `bash scripts/loop_check.sh`。評価が上がったら `make eval-update`。ルール追加のコミットでは `bash scripts/verify_no_code_change.sh <基準コミット>` で src/ の差分ゼロを確かめる

## ゲート

すべての候補が承認か却下で片づき、評価がベースライン以上。

## 完了

`loop/journal.md` に「下書き件数・再現率（duplicate の割合）・新しい候補・承認結果・評価の前後」を記録してコミットする。
