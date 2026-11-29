# CLAUDE.md — オントロジー型 請求書照合エージェント（サンプル）

貿易業務の請求書（運賃・商業・通関業者）を照合し、問題がなければ請求登録するエージェントのサンプル。
**判定ルールをコードの if 文ではなく YAML（データ）で持ち、ルールの追加・変更でコードを書き換えない**ことを実証する。

## 1. 設計の原則（すべての作業で守る）

1. **判定は決定的に行う。** 合否は pySHACL の検証結果で決める。LLM に最終判定をさせない。
2. **LLM の担当は4つだけ**：請求書からの抽出／費目・取引先の名寄せ候補／違反の説明文／文書・会議録（と確認キューの判断）からのルール候補の抽出。
3. **ルールは YAML で書き、出典を必須にする**（文書名とページ、または会議と発言の引用）。適用範囲（取引先・品目・有効期間）と、上書き対象（`overrides`）を持たせる。
4. **生成物は手で編集しない。** `generated/` は `make gen` で毎回作り直す（git 管理はする）。
5. **ルールを足すときにコードを変えない。** 回帰テストと評価で確かめる。
6. **実データは使わない。** サンプルは架空の取引先・金額で合成する（`data/samples/generate.py`）。

## 2. 構成と流れ

```
domain.yaml           業務の設定：オントロジーのパス、判定対象の書類の種類、照合相手（references）、抽出する項目の表記、ルールIDの系列
ontology/<名前>.yaml  LinkML（domain.yaml の ontology）。→ generated/<名前>.{owl,shacl}.ttl, <名前>_pydantic.py
vocab/*.skos.ttl      費目・取引先・通貨の同義語（SKOS）
rules/*.yaml          判定ルール（_schema.yaml がルール自体のスキーマ）。guidelines.yaml は判定に使わない目安
rules/_candidates/    rule_miner と learn が出す候補。人が承認すると rules/ に追記される
src/invoice_agent/
  compiler/           rules/*.yaml → generated/rules.shacl.ttl（SHACL-SPARQL）と rules_index.json
  kg/                 RDF 変換、Oxigraph（組込み）の参照書類ストア、SKOS 名寄せ
  agent/              LangGraph: extract → normalize → match → validate → explain → route
                        → register / human_review(interrupt) → learn
  llm/                LLM の差し替え口（mock / anthropic）
  rule_miner/         規程・会議録 → ルール候補
  candidates.py       候補の書き出し・承認・却下
  erp_mock/           請求登録 API のモック
ui/review_app.py      Streamlit：ルール候補の承認・修正・却下と、確認キューの判断
eval/                 cases/*.yaml（入力と期待判定）、run_eval.py、baseline.json
loop/                 backlog.md、journal.md、report_template.md
adoption/<案件名>/    導入の成果物（scope.yaml、catalog.yaml、frame.md、trace.md など。.claude/skills/adopt*）
scripts/new_case.py   make new-case：サンプルを消して新しい案件のひな形にする（templates/new_case/）
tests/fixtures/       テスト用の固定データ（サンプル一式）。テストは直下の rules/ や data/ に依存しない
```

直下が貿易請求書のサンプルのとき、`domain.yaml` の name は `trade-invoice`。`make new-case` 後は案件名になる。

ルールの項目は `<root>.<slot>` か `<root>.<slot>[<費目>].amount`。root は `domain.yaml` の `target.root` と `references` のキー
（サンプルでは `invoice / po / bl / contract / declaration`）、slot はオントロジーのスロット名、費目は `vocab/charge_types.skos.ttl` のローカル名。
**別の業務に合わせるときも src/ は変えない。** `domain.yaml`・オントロジー・語彙・ルールを変える（変えるのは adopt-3 で人が承認してから）。
`check` の種類は **compare / required / derive / match_count の4つ**。増やすのはコード変更なので、必ず人に聞く。

## 3. よく使うコマンド

```bash
make setup        # 依存を入れる（uv）
make gen          # generated/ を作り直す
make test         # pytest
make eval         # 評価してベースラインと比べる
make loop-check   # 1周の最後に必ず実行（scripts/loop_check.sh）
make mine         # 規程・会議録からルール候補
make review-ui    # レビュー画面
make new-case NAME=<案件名>   # サンプルを消して新しい案件を始める（消す内容を表示して確認する）
uv run invoice-agent process data/samples/invoices/F03.txt
```

テスト・評価では LLM は常にモック（`INVOICE_AGENT_LLM=mock`）。`--llm anthropic` は課金が発生するので人の確認なしに使わない。

## 4. ループの回し方（1周＝1タスク＝1コミット）

1. `loop/backlog.md` の「未着手」の先頭タスクを1つだけ取る。大きければ分割して backlog に戻す
2. 先に評価ケース（`eval/cases/`）かテスト（`tests/`）を足し、何が通れば完了かを決める
3. 実装する
4. `bash scripts/loop_check.sh`（ruff → pytest → `make gen` で generated/ が変わらないこと → 評価のベースライン比較）
5. 評価がベースラインより下がったら直してから進む。**3回直して戻らなければ止めて journal に記録し、人に判断を求める**
6. `loop/journal.md` に記録：やったこと、評価の数字（前回比）、気づいた課題、次の候補
7. コミット（メッセージは `loop: <タスク名>`）。評価が上がったら `make eval-update` で `eval/baseline.json` も更新して同じコミットに入れる
8. 新しい課題を backlog に足し、優先順を見直す

`.claude/settings.json` の Stop フックが `scripts/loop_check.sh` を実行し、失敗したら作業を終えさせない。
スラッシュコマンド：`/loop [周回数]`、`/add-rule <内容と出典>`、`/eval`。
日次レポートは `loop/report_template.md` に沿って出す（人が判断すべき事項だけを抜き出す）。

## 5. 止まって人に聞く条件

- 設計の原則（1章）を変えたくなったとき
- `check` の種類を増やすなど、ルールの表現力に関わる変更をするとき
- 評価指標や評価ケースの期待値を変えたいとき（**期待値を実装に合わせて書き換えるのは禁止**）
- 外部サービスの追加、課金が発生する API の呼び出し
- 評価が3回直しても戻らないとき

## 6. 書き方の約束

- Python 3.12、`uv`、`ruff`（`generated/` は対象外）、`pytest`
- ルール候補は `rules/_candidates/` に出し、`rules/` へは承認（`invoice-agent approve` かレビュー画面）で反映する
- M5 の確認：ルール追加のコミットで `bash scripts/verify_no_code_change.sh <基準コミット>` が通ること（src/ の差分ゼロ）
- 判定結果には必ずルールIDと出典を含める（validate ノードが rules_index.json から付ける）
