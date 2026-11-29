---
name: adopt-3-frame
description: 導入手順の3番目。判断カタログの概念をオントロジー・語彙（SKOS）に対応づけ、各判断を check 4種（compare / required / derive / match_count）で表せるかを判定して、カバレッジと「枠」の変更案を adoption/<案件名>/frame.md にまとめる。「枠を設計して」「オントロジーを作って」「カバレッジを出して」で使う。
---

# adopt-3 枠の設計（オントロジー・語彙・カバレッジ）

引数: `<案件名>`。前提: `catalog.yaml` が adopt-2 のゲートを通っている。

この工程の成果は**提案**であり、`domain.yaml`・`ontology/`・`vocab/`・`rules/_schema.yaml` は書き換えない。変更は人が承認してから、別のループの1周として行う（CLAUDE.md 5章）。

`make new-case` 直後は、オントロジーが最小のひな形（判定対象 `Target` / `TargetDocument` だけ）になっている。この場合は「オントロジーの変更案」が設計の中心になる。

## 手順

1. 今の枠を読む：`domain.yaml`（判定対象・照合相手・項目の表記）、オントロジー（`domain.yaml` の `ontology`。クラスとスロット）、`vocab/*.skos.ttl`（費目・取引先・通貨）、`rules/_schema.yaml`（check の書き方）、既存の `rules/*.yaml`
2. 判断カタログの各件に、次の列を足す

   ```yaml
     expressible_as: compare     # compare / required / derive / match_count / override / guideline / not_expressible / not_a_rule
     maps_to:
       fields: [invoice.total_amount, po.total_amount]   # ルールの項目の書き方（<root>.<slot> か <root>.<slot>[<費目>].amount）
     rule_ref: R-TOL-001         # 同じ内容の既存ルール・ガイドラインがあればその ID。なければ書かない
     frame_note: null            # 表せない理由、足りない概念など
   ```

   - `strength: should` は `guideline`（判定に使わず、人の確認に回す目安）にする
   - `kind: exception` は `override`（元ルールの一部だけを上書きする）にする
   - 4種で表せない判断は `not_expressible` とし、`frame_note` に理由を書く
3. 検査とトレース表を出す

   ```bash
   uv run python scripts/adopt/adopt_tools.py check-catalog adoption/<案件名>   # maps_to.fields がオントロジーで解決できるかも見る
   uv run python scripts/adopt/adopt_tools.py trace adoption/<案件名>           # trace.md を作る
   ```

4. `adoption/<案件名>/frame.md` を書く。見出しは次の4つ
   - **カバレッジ**：`expressible_as` 別の件数。4種で表せる割合（目安8割）
   - **語彙の不足**：`concepts` のうち、オントロジーのスロットにも語彙にもないもの（費目なら `charge:` に足す SKOS 案を書く）
   - **オントロジーと domain.yaml の変更案**：足りないクラス・スロットを LinkML の差分の形で書く。根拠の判断 ID を必ず付ける。
     判定対象の種類（`target.kinds`）、照合相手（`references`：クラス・判定対象側の番号スロット・リンクスロット・データのフォルダ）、
     書類の項目の表記（`labels`）も合わせて案にする。オントロジーの「エンジンの前提」（Document・Line・ChargeAmount・Supplier と
     そのスロット）は消さない
   - **人に決めてほしいこと**：`not_expressible` の扱い（guideline に逃がすか、check の種類を増やすか）、オントロジー変更の採否
   - あわせて `trace.md` の「出典の引用が資料に見つからないルール」と「カタログから参照されていないルール」を載せる。既存ルールに、今回の資料では根拠が確認できないものがあるということなので、人の確認事項にする

## ゲート

`check-catalog` が0件。`frame.md` の「人に決めてほしいこと」に人が答えた。オントロジーや `domain.yaml` を変える場合は、その変更（`make gen` と `loop_check` を含む）を先に1周で済ませる。この変更で `src/` を変える必要が出たら止めて人に聞く（エンジンの前提で表せない業務）。

## 完了

`loop/journal.md` にカバレッジの数字と、人に聞いたことを記録してコミットする。
