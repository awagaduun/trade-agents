---
description: ルールYAMLを1件追加する（ルール → 評価ケース → loop_check）
argument-hint: "<ルールの内容と出典>"
---

次のルールを追加してください: $ARGUMENTS

手順（src/ のコードは変更しないこと。変更が必要になったら止めて人に聞く）:
1. 出典を確認する。文書なら文書名とページ、会議なら会議日と発言の引用が必要。なければ止めて人に聞く
2. `rules/_schema.yaml` と既存の `rules/*.yaml` を読み、既存の check の種類（compare / required / derive / match_count）で書けるか確かめる。書けなければ止めて人に聞く（種類を増やすのはコード変更）
3. 適切なファイルに追記する。既存ルールの一部だけを変えるなら `overrides` を使う。ID は同じ系列の次の番号
4. このルールで「違反になるケース」と「違反にならないケース」を `eval/cases/` に足す（必要なら `data/samples/` に合成データも足す。実データは使わない）
5. `make gen` → `bash scripts/loop_check.sh`
6. `git diff --stat -- src/` が空であることを確かめる
7. `loop/journal.md` に記録し、`loop: add-rule <ID>` でコミットする
