---
name: adopt
description: 実案件の規程・契約・会議録から、このアプリ（判定ルールをYAMLで持つ照合エージェント）に適用するまでの手順を、adopt-1〜6 の順に進める。「案件に適用して」「導入を進めて」「新しい業務に当てはめて」などで使う。引数は案件名（adoption/<案件名>/ に成果物を置く）。
---

# 導入の全体手順（adopt）

引数: `<案件名>`（例 `sample-trade`）。成果物はすべて `adoption/<案件名>/` に置く。

## 始める前に（新しいリポジトリのとき）

`domain.yaml` の `name` が `trade-invoice`（サンプルのまま）で、案件がサンプルと別なら、先にサンプルを消す。
消す内容を人に見せ、了承を得てから実行する（`make new-case` は消す一覧を表示する）。

```bash
make new-case NAME=<案件名>          # 了承を得たら YES=1 を付けて実行
```

続けて `bash scripts/loop_check.sh` を通し、`loop: new-case <案件名>` でコミットする。資料と過去実績は `data/private/`（git に入らない）に置いてもらう。

## 流れ

| 順 | skill | 成果物 | 次に進む条件（ゲート） |
|---|---|---|---|
| 1 | `adopt-1-scope` | `scope.yaml` | 正解付きの過去実績の置き場所と件数が書けている |
| 2 | `adopt-2-catalog` | `catalog.yaml` | `check-catalog` が問題0件（引用が原文と一致） |
| 3 | `adopt-3-frame` | `catalog.yaml` に列追加、`frame.md` | 表せない判断の扱いを人が決めた。オントロジー変更案は人が承認した |
| 4 | `adopt-4-eval` | `eval/cases/` の追加、`trace.md` | ルール化する判断ごとに、違反になる評価ケースがある |
| 5 | `adopt-5-rules` | `rule_drafts.yaml`、`rules/_candidates/` | 候補を人が承認し、`make eval` がベースライン以上 |
| 6 | `adopt-6-shadow` | `shadow.md` | 一定期間、見逃し（本来NGをOKにした件数）がゼロ |

## 進め方の約束

- 1つの skill を終えたら、そのゲートを満たしているかを確かめてから次へ進む。満たしていなければ止めて、何が足りないかを人に伝える
- 各 skill の最後に `bash scripts/loop_check.sh` を実行し、`loop/journal.md` に記録して `loop: adopt-<番号> <案件名>` でコミットする
- AI（あなた）が担うのは「読む・候補を書く・説明する」だけ。合否は `scripts/adopt/adopt_tools.py` と `make eval` の結果で決める
- 次のことは自分で決めずに人に聞く（CLAUDE.md 5章と同じ）
  - オントロジーのクラスやスロットの追加・変更、check の種類の追加
  - 評価ケースの期待値を変えること（実装に合わせて書き換えるのは禁止）
  - ルール候補の承認（`invoice-agent approve` かレビュー画面で人が行う）
  - `--llm anthropic` など課金が発生する呼び出し
- 実データは git に入れない。実案件の資料は `data/private/`（.gitignore 済み）に置き、`scope.yaml` からはパスだけを参照する

## 状況の確認

途中から再開するときは、`adoption/<案件名>/` の成果物と `uv run python scripts/adopt/adopt_tools.py trace adoption/<案件名>` の集計を見て、どのゲートまで済んでいるかを判断する。
