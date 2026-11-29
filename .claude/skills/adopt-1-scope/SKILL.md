---
name: adopt-1-scope
description: 導入手順の1番目。対象業務・書類・取引先・読む資料・評価に使う過去実績を決め、adoption/<案件名>/scope.yaml を作る。「対象を決めて」「スコープを作って」で使う。
---

# adopt-1 対象選定（scope.yaml）

引数: `<案件名>`

## 手順

1. 人から次を聞き取る（資料や会話に書いてあれば、そこから埋めて確認だけ取る）
   - 対象の判定業務（例：運賃請求書の照合と登録）と、判定結果の種類（自動登録／確認に回す／差し戻し）
   - 書類の種類と、照合の相手になる書類（発注・B/L・契約など）
   - 最初に対象にする取引先（1〜2社から始める）
   - 読む資料：規程・契約・会議録・チェックリスト・差し戻しメール
   - **人の判定結果が残っている過去案件**の置き場所と件数
2. `adoption/<案件名>/scope.yaml` を下の形で書く
3. ゲートを確かめる。過去実績が30件未満、または判定結果が残っていない場合は止めて人に伝える（評価ができないため、この業務は対象に向かない）

## scope.yaml の形

```yaml
case: <案件名>
task: 判定業務の一文説明
decisions: [auto_register, hold_for_review]   # 判定結果の種類
documents:                                    # 判定に使う書類とオントロジー上のクラス
  - {name: 運賃請求書, class: FreightInvoice, role: 判定対象}
  - {name: 発注, class: PurchaseOrder, role: 照合相手}
suppliers: [架空海運A]                         # 最初の範囲
sources:                                      # 読む資料（リポジトリからの相対パス）
  - {path: data/samples/docs/支払規程_v3.txt, kind: doc}
  - {path: data/samples/meetings/2026-10-15_定例.txt, kind: meeting}
history:                                      # 正解付きの過去実績
  location: eval/cases/                       # 実案件では data/private/history/ など
  count: 33
  has_human_decision: true
first_slice: 最初の2週間で通す範囲（取引先・書類・ルール本数）
open_questions: []                            # 人に確認したいこと
```

- 資料ファイルの1行目に `文書名: ...` か `会議: YYYY-MM-DD ...` があると、出典名が自動で決まる（`rule_miner.source_meta`）。ない資料には1行目に足す
- `documents.class` が今のオントロジーにないクラスなら、その旨を `open_questions` に書く（adopt-3 で扱う）
- `make new-case` 後なら `adoption/<案件名>/scope.yaml` のひな形があるので、それを埋める

## 完了

`loop/journal.md` に「対象・資料の本数・過去実績の件数」を記録してコミットする。
