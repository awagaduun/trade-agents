# オントロジー型 請求書照合エージェント（サンプル）

貿易業務の請求書（運賃請求書・商業請求書・通関業者請求書）を、発注・B/L・契約・輸入申告と突き合わせてチェックし、
問題がなければ請求登録、問題があれば人の確認キューに回すエージェントのサンプルです。OSS だけで動きます。

既存の PoC では判定ルールをコードの if 文で持っていたため、ルールが増えるたびに開発が必要で、顧客が自分で保守できませんでした。
このリポジトリでは **ルールをコードから外して YAML（データ）として持ち**、ルールの追加・変更でコードを書き換えずに済むことを示します。

> サンプルの取引先・金額・規程・会議録はすべて架空です。実データは含みません。

**別の案件・別の業務に使う**ときは、下の「[新しい案件を始める](#新しい案件を始める)」を参照してください。
書類の種類・照合相手・抽出する項目は `domain.yaml` とオントロジーに書き、エンジンのコード（`src/`）は変えません。

## しくみ

```
請求書(PDF/テキスト)
   │ extract    … LLM が項目を抜き出す（Pydantic モデルは LinkML から生成）
   │ normalize  … SKOS 辞書で費目・取引先・通貨を概念に対応付け。辞書にない表記は LLM が候補を出し unmapped に
   │ match      … Oxigraph（組込み）から発注・B/L・契約・輸入申告を探し、RDF グラフを作る
   │ validate   … pySHACL で検証。ルールは rules/*.yaml から生成した SHACL-SPARQL。違反にはルールIDと出典
   │ explain    … LLM が違反と出典から理由文を作る（判定は変えない）
   │ route      … 違反なし → 自動登録 / 違反・unmapped・ガイドライン該当 → 確認キュー（LangGraph interrupt）
   │ register   … ERP モックに登録
   └ learn      … 人の判断と理由を、ルール候補 YAML として rules/_candidates/ に書き出す
```

| 役割 | 使うもの |
|---|---|
| 業務の設定 | `domain.yaml`（判定対象の書類の種類、照合相手、抽出する項目、ルールIDの系列） |
| スキーマ | LinkML（`domain.yaml` の `ontology`。サンプルは `ontology/trade.yaml` → OWL / SHACL / Pydantic を `generated/` に生成） |
| 用語 | SKOS（`vocab/*.skos.ttl`。例：O/F・Ocean Freight・海上運賃 → `charge:ocean_freight`） |
| ルール | YAML（`rules/*.yaml`、スキーマは `rules/_schema.yaml`）→ SHACL-SPARQL にコンパイル |
| 判定 | RDFLib + pySHACL（決定的。LLM は判定しない） |
| 参照書類のストア | Oxigraph（プロセス内に組み込み。サーバーは立てない） |
| エージェント | LangGraph（確認キューは interrupt + SQLite チェックポイント） |
| LLM | 差し替え可能。既定は Anthropic API（`ANTHROPIC_API_KEY`）、キーがなければモック |
| PDF のテキスト化 | Docling（任意依存：`uv sync --extra pdf`） |
| レビュー画面 | Streamlit |

## はじめかた

```bash
make setup         # uv sync
make gen           # generated/ を作り直す
make test          # pytest（LLM はモック）
make eval          # 評価ケース30件 → 一致率などをベースラインと比較
make loop-check    # ruff / pytest / 生成物の差分なし / 評価のベースライン比較
```

請求書を処理する:

```bash
uv run invoice-agent process data/samples/invoices/F01.txt   # 自動登録
uv run invoice-agent process data/samples/invoices/F03.txt   # 金額差2% → 確認キュー
uv run invoice-agent queue
uv run invoice-agent review <thread_id> approve --reason "B社は港湾混雑の追加費用で2%まで許容と合意済み"
uv run invoice-agent candidates                               # learn が出したルール候補
```

規程・会議録からルール候補を出して、画面で承認する:

```bash
make mine          # 既定はサンプルの規程・会議録。案件では make mine MINE_FILES="data/private/規程.pdf ..."
make review-ui     # 承認すると rules/ に追記され、generated/ がコンパイルし直される
```

実 LLM を使うときは `ANTHROPIC_API_KEY` を設定し、`--llm anthropic` を付けます（課金が発生します）。
モデルは `INVOICE_AGENT_MODEL` で変えられます（既定 `claude-opus-5-5`）。

## 新しい案件を始める

このリポジトリは「サンプル入りの導入キット」です。新しい案件では、サンプルを消した状態から始めます。

1. **リポジトリを作る**：GitHub でこのリポジトリを「Template repository」に設定し、「Use this template」で案件用のリポジトリを作る
   （fork や clone ではサンプルが git の履歴に残る。テンプレートから作ると履歴なしで始まる）
2. **サンプルを消す**：

   ```bash
   make setup
   make new-case NAME=<案件名>      # 消す内容を表示して確認してから実行（例 NAME=expense-check）
   git add -A && git commit -m "new-case <案件名>"
   ```

   | 消えるもの | 置かれるもの |
   |---|---|
   | `data/samples/`、`adoption/sample-trade/`、`eval/cases/`、`rules/` のルールと候補、`ontology/trade.yaml`、`generated/`、取引先・費目の辞書の中身、`loop/` の記録 | 最小のオントロジー `ontology/<案件名>.yaml`、`domain.yaml` のひな形、空のルールファイル、0件の評価ベースライン、`adoption/<案件名>/scope.yaml` |

   エンジン（`src/`）、skill（`.claude/skills/`）、スクリプト、UI、テストは残る。テストは `tests/fixtures/sample-trade/`
   の固定データでエンジンを検証するので、サンプルを消しても `make loop-check` は通る。
3. **導入の手順を進める**：Claude Code で `/adopt <案件名>`。資料と過去実績は `data/private/`（git に入らない）に置く。
   adopt-3（枠の設計）で `domain.yaml` とオントロジーを業務に合わせて書き換える（人の承認のうえで）

別の業務に使うときの前提：エンジンは、判定対象の書類が「書類番号・日付・取引先・通貨・合計・明細（区分と金額）」を持つことを前提にしています
（請求・経費・発注などの業務書類）。照合相手（発注・契約など）は `domain.yaml` の `references` で何種類でも足せます。

## ブラウザで試す（Streamlit Community Cloud）

`ui/review_app.py` をエントリポイントにすれば、そのまま Community Cloud で動きます。手順は [docs/deploy_streamlit_cloud.md](docs/deploy_streamlit_cloud.md)。
サイドバーからサンプル請求書を処理し、確認キューでの判断 → ルール候補 → 承認 → 再処理、までを画面だけで試せます。

## ルールの書き方

```yaml
- id: R-TOL-001
  name: 運賃請求の金額許容差
  applies_to: FreightInvoice
  scope: { supplier: "*", valid_from: 2026-04-01 }
  check: { compare: invoice.total_amount, with: po.total_amount, tolerance_pct: 1.0 }
  on_violation: hold_for_review
  source: { doc: "支払規程_v3.pdf", page: 12, quote: "運賃は発注額の±1%以内" }

- id: R-TOL-001-A
  overrides: R-TOL-001          # 書いた項目だけを上書き。基本ルールの適用範囲からは自動で外れる
  scope: { supplier: "架空海運A", valid_from: 2026-10-15 }
  check: { tolerance_pct: 3.0 }
  source: { meeting: "2026-10-15 定例", quote: "A社は燃油サーチャージ変動のため3%まで許容" }
```

`check` は4種類です。

| 種類 | 意味 | 例 |
|---|---|---|
| `compare` | 2つの項目の差が許容差を超えたら違反 | 請求額と発注額、通関料と契約単価 |
| `required` | 項目や書類がなければ違反 | 登録番号、対応する B/L |
| `derive` | `when` が成り立つとき `then` が成り立たなければ違反 | CIF なら買主宛の海上運賃は不可 |
| `match_count` | 2つの値の集合（件数と値）が一致しなければ違反 | 請求書と B/L のコンテナ番号 |

項目は `invoice.total_amount`、`contract.rates[thc].amount` のように書きます（root：invoice / po / bl / contract / declaration、
slot：`ontology/trade.yaml` のスロット、費目：`vocab/charge_types.skos.ttl` の概念）。
スキーマにない項目・辞書にない取引先や費目・出典のないルールは、コンパイル時にエラーになります。

## 評価

`eval/cases/*.yaml` に入力（請求書）と期待判定（振り分け・違反ルールID・ガイドライン・unmapped）を置きます。
期待判定は各ケースに仕込んだ異常から人が決めたもので、実装の出力から作っていません（`data/samples/generate.py`）。

| 指標 | 意味 |
|---|---|
| match_rate | すべての項目が期待どおりだったケースの割合（一致率） |
| decision_accuracy | 自動登録／確認キューの振り分けの正解率 |
| false_alarms / misses | 誤検知（自動登録すべきものを止めた）／見逃し（止めるべきものを登録した） |
| rule_fp / rule_fn | ルール単位の誤検知・見逃し |

## 開発の回し方

Claude Code が小さな1周（backlog の先頭1件 → テストか評価ケース → 実装 → `scripts/loop_check.sh` → journal → コミット）を繰り返して進めます。
詳細は [CLAUDE.md](CLAUDE.md)、進み具合は [loop/journal.md](loop/journal.md)、次のタスクは [loop/backlog.md](loop/backlog.md)。
