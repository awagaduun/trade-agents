---
name: adopt-2-catalog
description: 導入手順の2番目。scope.yaml の資料（規程・会議録など）を読み、判断の記述を1文1件で抜き出した判断カタログ adoption/<案件名>/catalog.yaml を作り、引用が原文と一致するかを機械的に確かめる。「資料を読んで」「判断カタログを作って」で使う。
---

# adopt-2 資料の読解（catalog.yaml）

引数: `<案件名>`。前提: `adoption/<案件名>/scope.yaml` がある。

この工程では、あなた（Claude）が LLM の役割をする。ルールYAMLやオントロジーはまだ書かない。資料に書いてある判断を、解釈を足さずに表へ移すだけにする。

## 手順

1. `scope.yaml` の `sources` を1本ずつ全文読む
2. 判断の記述を見つけるたびに1件書く。判断の記述とは次のどれか
   - 金額・数量などの許容差（「±1%以内」「上限とする」）
   - 必須の記載・必須の書類（「記載を要する」「確認する」）
   - 書類間の一致（「一致すること」）
   - 条件から導かれる扱い（「CIF の条件では…支払わない」）
   - 既存の判断の例外（「A社は3%まで許容」）→ `kind: exception` と `exception_of`
   - 望ましい・目安（「望ましい」「原則として」）→ `strength: should`
3. 判断でない記述（進行・挨拶・「来週確認します」など）は書かない
4. 書き終えたら検査する

   ```bash
   uv run python scripts/adopt/adopt_tools.py check-catalog adoption/<案件名>
   ```

   引用の不一致が出たら、原文を読み直して `quote` を**原文どおりに**直す（言い換えない）。見つからない判断は消す
5. 同じ資料を最初から読み直し、抜けがないか2回目の確認をする。1回目と2回目で迷った箇所は `ambiguity` に書く（顧客への確認事項になる）

## catalog.yaml の1件の形

```yaml
- id: J-001
  source: {doc: 支払規程_v3.pdf, page: 12}        # 会議なら {meeting: "2026-10-15 定例", speaker: "佐藤（物流）"}
  quote: 運賃は発注額の±1%以内とする              # 原文をそのまま。句読点の違い以外は変えない
  kind: tolerance           # tolerance / required / consistency / derivation / exception / guideline / other
  strength: must            # must（〜こと・〜とする）/ should（望ましい）/ info
  applies_to: FreightInvoice  # 書類の種類。オントロジーのクラス名が分かればそれ、なければ日本語のまま
  concepts: [運賃, 発注額]   # 判断に出てくる名詞（adopt-3 で語彙・スロットに対応づける）
  values: {tolerance_pct: 1.0}
  scope: {}                 # 取引先・品目・有効期間の限定があれば
  exception_of: null        # 例外なら元の判断の id
  ambiguity: null           # 解釈が分かれる点
```

- `source.doc` と `source.meeting` は、資料1行目の `文書名:` / `会議:` と同じ表記にする（検査はこの名前で原文を探す）
- 数値は `values` に数で入れる（「±1%」→ `tolerance_pct: 1.0`）

## ゲート

`check-catalog` の問題が0件。`ambiguity` が残っていれば `scope.yaml` の `open_questions` に移して人に伝える。

## 完了

`loop/journal.md` に「判断の件数（kind 別）・あいまいな点の数」を記録してコミットする。
