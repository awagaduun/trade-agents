# Journal（ループ1周ごとの記録）

書式: 日付 / 周 / タスク / やったこと / 評価（前回比）/ 気づいた課題 / 次の候補

---

## 2026-11-28 M0 リポジトリとループの土台
- やったこと: ディレクトリ構成、`pyproject.toml`（uv）、`Makefile`（setup / gen / test / eval / loop-check）、`CLAUDE.md`、
  `scripts/loop_check.sh`、Stop フック（`.claude/settings.json` → `scripts/stop_hook.sh`）、`/loop` `/add-rule` `/eval`、
  ケース0件でも動く `eval/run_eval.py`、backlog（M1〜M5 を1周サイズに分割）
- 評価: cases 0（ベースラインも 0 件）
- 気づいた課題:
  - `.claude/commands/loop.md` の `/loop` は Claude Code 組込みの `/loop`（定期実行）と名前が同じ。どちらが優先されるか環境で確認が要る
  - generated/ の差分チェックは「HEAD との比較」ではなく「make gen の前後で変わらないこと」にした（ルールを足した周ではコミット前に generated/ が変わるのが正しいため）
- 次の候補: M1-1

## 2026-11-28 M1〜M4 bootstrap（1周＝1コミットの例外）
- 経緯: 最初のセッションで「エージェントアプリを作る」依頼を受け、M1〜M4 を1回の作業でまとめて作った。
  1周＝1コミットの原則から外れるため、ここに記録する。M5 以降はループで1周ずつ進める
- やったこと:
  - M1: LinkML オントロジー（請求書3種と参照書類）、SKOS 辞書（費目13・取引先7・通貨4）、合成データ生成
    （請求書30件、発注20、B/L20、契約9、輸入申告9）。`make gen` で OWL / SHACL / Pydantic を生成（出力は決定的）
  - M2: ルールスキーマ（LinkML）、コンパイラ（compare / required / derive / match_count → SHACL-SPARQL、
    scope と overrides の解決）、ルール23件＋ガイドライン2件、評価ケース30件
  - M3: LangGraph エージェント（extract → normalize → match → validate → explain → route → register / human_review → learn）、
    LLM 差し替え（mock / anthropic）、Oxigraph 参照ストア、ERP モック、確認キュー（interrupt + SQLite）、CLI
  - M4: rule_miner（規程1本・会議録2本 → 候補3件、既存ルールと同じ5件は重複として出さない）、候補の承認・却下、
    Streamlit レビュー画面
- 評価: cases 0 → 30、match_rate — → 1.000、decision_accuracy — → 1.000、誤検知 0、見逃し 0（ベースライン更新）
- 気づいた課題:
  - 一致率 100% は、モック LLM の抽出が合成サンプルの体裁に合わせてあるため。実 LLM・実 PDF での抽出精度は未評価（N-2、要課金の確認）
  - 「BAF は海上運賃の15%以内」のような**2項目の比率**は compare（差と許容差）では書けない。check の種類の追加はコード変更なので人の判断が要る
  - derive の条件で取引先（IRI）を値として比べられない（scope でなら書ける）
  - pySHACL の SPARQL 制約は VALUES 句を受け付けないため、scope の取引先は FILTER IN で書いた
  - learn は compare 違反の承認からだけ上書き候補を作る（モック）。derive / required 違反を承認したときにどう学ぶかは方針が要る
  - rule_miner のモックは決まった言い回しのパターンでしか拾えない。実 LLM の抽出結果は必ずレビュー画面で人が確認する前提
- 次の候補: M5-1

## 2026-11-28 M4 修正: ルール候補のテストを、ルールの増減に依存しない形にする
- 経緯: M5-1 で規程の候補（配送料の上限）を承認したら、M4 のテスト2件が落ちた。テストが本物の rules/ を使い、
  「この候補が新規に出る」を ID で決め打ちしていたため。ルールを足すとテスト（コード）の修正が要るのは原則5に反する
- やったこと: 本物の文書は「候補か既存ルールの重複か」を内容で確かめる形にし、承認の流れはテスト用の文書で確かめる形に書き換えた
- 評価: 変化なし（テストのみの変更）
- 気づいた課題: 本物の rules/ を前提にしたテストは今後も同じ問題を起こす。新しいテストは tmp_rules と専用の入力で書く
- 次の候補: M5-1

## 2026-11-28 M5-1 新パターン「通関業者の配送料が契約単価を超過」をルールYAMLの追加だけで判定する
- やったこと:
  1. 先に評価ケース K11（配送料 30,000 / 契約単価 25,000）を足した（合成データは generate.py に追記）
  2. 評価: cases 30 → 31、match_rate 1.000 → 0.968、見逃し 0 → 1（K11 が自動登録になった）
  3. `make mine` で規程 p.15「通関業者の配送料は料金契約の単価を上限とする」から候補 R-TOL-008 が出た
  4. `invoice-agent approve rules/_candidates/mined_R-TOL-008.yaml` で承認 → rules/tolerance.yaml に追記、generated/ を再生成
- 評価: cases 31、match_rate 0.968 → 1.000、見逃し 1 → 0（ベースライン更新）
- コード変更: `bash scripts/verify_no_code_change.sh 94ffbff` で src/ の差分ゼロを確認。変わったのは
  rules/tolerance.yaml、generated/（再生成）、data/samples、eval/cases、eval/baseline.json、loop/ だけ
- 気づいた課題:
  - mine で G-003（保険料の確認）と R-TOL-001-B（B社 2026-12-01 から2%）の候補も出た。G-003 は文頭の「あと、」が残っており、人の手直しが要る
  - 期待値の R-TOL-008 という ID はケースを書いた時点で「次に振られる番号」を見込んで書いた。候補の ID が変わるとケースも直す必要がある
- 次の候補: M5-2

## 2026-11-28 M2 修正: 上書きルールのテストを、上書きの増減に依存しない形にする
- 経緯: M5-2 で R-TOL-001 の上書き（B社）を承認したら、test_override_is_merged_and_excluded_from_base が落ちた。
  本物の rules/ で「R-TOL-001 の上書きは A社だけ」と決め打ちしていたため（M4 修正と同じ種類の問題）
- やったこと: 「A社の範囲が除外範囲に含まれる」で確かめる形にした。ほかのテストも本物の rules/ の件数・一覧を決め打ちしていないか見直した
- 評価: 変化なし（テストのみの変更）
- 次の候補: M5-2

## 2026-11-28 M5-2 新パターン「架空海運B 2026-12-01 以降は2%まで許容」を会議録の候補の承認だけで判定する
- やったこと:
  1. 先に評価ケース F11（12/05・差1.5% → 自動登録）と F12（12/10・差2.5% → R-TOL-001-B 違反）を足した
  2. 評価: cases 31 → 33、match_rate 1.000 → 0.939、誤検知 0 → 1（F11 を止めた）
  3. 2026-11-20 定例の発言から出ていた候補 R-TOL-001-B（overrides R-TOL-001、scope 架空海運B・2026-12-01〜、2%）を承認
- 評価: cases 33、match_rate 0.939 → 1.000、誤検知 1 → 0（ベースライン更新）
- コード変更: `bash scripts/verify_no_code_change.sh a0189db` で src/ と tests/ の差分ゼロを確認
- 気づいた課題:
  - 上書きの承認で、同じ種類のテストの決め打ちがもう1件見つかった（M2 修正として別コミット）。M5 の確認では tests/ も変わっていないことを見るべき
  - 期待値に未承認ルールの ID を書く運用（N-6）は人に決めてもらう
- 次の候補: N-1（確認キュー → learn → 承認 → 再評価の一本道テスト）

## 2026-11-28 Streamlit Community Cloud で動かす準備
- やったこと:
  - `requirements.txt`（uv.lock から生成。`make requirements`、loop_check で一致を確かめる）、`.streamlit/config.toml`、Secrets の例、
    手順書 `docs/deploy_streamlit_cloud.md`
  - レビュー画面: パッケージを入れていなくても `src/` を読み込む、実行時データの置き場所に書けなければ一時ディレクトリを使う、
    Secrets を環境変数に写す、**明示しない限りモック LLM**（公開した画面から課金 API を呼ばないため）
  - 画面だけで試せるよう、サイドバーにサンプル処理・貼り付け処理・ルール候補抽出・リセットを追加。「登録済み」タブを追加
  - 不具合修正: 画面でルールを承認しても、読み込み済みのエージェントが古いルールで判定し続けていた → 承認後に作り直す
- 確認: 送るファイルだけを複製し、Python 3.12 の新しい環境に requirements.txt だけを入れて（パッケージは入れずに）起動。
  ブラウザで「処理 → 確認キューで承認 → 候補を承認 → 再処理で自動登録」まで例外なく動いた
- 評価: 変化なし（cases 33、一致率 1.000）
- 気づいた課題: docs.streamlit.io にこの環境から接続できず、Community Cloud の仕様（依存ファイルの優先順位、
  private リポジトリの公開範囲、Secrets の渡り方）は確認できていない。どれに転んでも動くように作ったが、実際のデプロイで確かめる必要がある

## 2026-11-29 導入スキル（adopt / adopt-1〜6）と補助スクリプト
- やったこと:
  - `.claude/skills/adopt*`：実案件の資料からこのアプリに適用するまでの手順を、対象選定 → 資料の読解（判断カタログ）→ 枠の設計 → 評価セット → ルール下書き → 並行運用 の6つの skill と、全体を進める `adopt` にした
  - `scripts/adopt/adopt_tools.py`：AI が書いたものを決定的に確かめる検査（引用が原文のそのページにあるか、項目がオントロジーで解決できるか、トレース表、既存ルールとの重複判定）。src/ は変更なし
  - `tests/test_adopt_tools.py`：5件
- 評価: 変化なし（cases 33、一致率 1.000）
- 次の候補: 導入スキルをこのリポジトリのサンプル資料に当てはめ、AI の抽出で既存ルールを再現できるか確かめる

## 2026-11-29 adopt-1 sample-trade（対象選定）
- 対象: 請求書3種（運賃・商業・通関業者）、資料3本（支払規程_v3、定例 2026-10-15・2026-11-20）、過去実績 33件（自動登録 7、確認 26）
- ゲート: 30件以上あるので通過

## 2026-11-29 adopt-2 sample-trade（判断カタログ）
- 判断 16件（required 2、consistency 3、tolerance 6、derivation 1、exception 2、guideline 2）。会議の進行や「来週確認します」は判断でないので除いた
- check-catalog: 問題 0件（16件すべての引用が原文の該当ページにそのまま存在）
- あいまいな点 4件を scope.yaml の open_questions に移した（J-003 国内事業者の範囲、J-010「等」の範囲、J-014 適用開始日、J-016 合意の成否）

## 2026-11-29 adopt-3 sample-trade（枠の設計）
- カバレッジ: 16/16（compare 8、required 2、derive 2、override 2、guideline 2、表せない 0）。語彙の不足なし
- オントロジー変更案 1件: 「国内事業者」を表す項目がない（J-003。R-REQ-005 は通関業者請求書に絞って代用）。adoption/sample-trade/frame.md に差分案
- trace: 既存ルール 21件のうち 12件は出典の引用が今回の資料（支払規程_v3.txt・定例2本）に見つからない。G-001 の会議録は資料にない
- ゲート: 人の回答待ち（frame.md「人に決めてほしいこと」4件）。サンプルなのでオントロジーは変えずに次へ進めた

## 2026-11-29 adopt-4 sample-trade（評価セット）
- trace で「違反になる評価ケース」がない判断を探した: J-014（A社3%許容、R-TOL-001-A）だけ。許容内の F04 はあったが超過のケースがなかった
- F13 を追加（A社・2026-11-18・金額差3.5% → R-TOL-001-A 違反。合成、generate.py に追記して make samples）
- 評価: cases 33 → 34、一致率 1.000 のまま（ベースライン更新）
- ゲート: ルール化する判断（compare/required/derive/override）すべてに違反ケースあり。J-015（G-003、未承認の目安）は対象外

## 2026-11-29 adopt-5 sample-trade（ルールの下書き）
- 判断カタログ16件すべてについて、既存ルールを見ずにカタログとスキーマから下書きを書いた（adoption/sample-trade/rule_drafts.yaml）
- draft-rules: duplicate 15、new 1、invalid 0。既存ルールの再現率 15/16 = 94%
- new の J-010: 規程の文言どおり「CIF・CFR」に限定して書いたため、R-INC-001（CPT・CIP・DAP・DPU・DDP も含む）と不一致。どちらが正しいかは人の判断（frame.md の3番）なので候補は書き出していない
- 未処理の候補: G-003（保険料の確認、以前からの候補）。承認は人が行う
- src/ の差分ゼロ（verify_no_code_change.sh 55ced93）。評価は変化なし（34件、一致率 1.000）

## 2026-11-29 adopt-6 sample-trade（並行運用）
- 運用期間の実データがないので、評価ケース34件の期待値を人の判定とみなした。一致 34/34、見逃し 0、止めすぎ 0、learn の候補 0
- CLI で F13・F09・F11 を処理し、確認キューに F13・F09 が入ることを確かめた（data/runtime は片づけた）
- 導入スキルを一通り当てはめた結果、人の判断が必要な事項は adoption/sample-trade/frame.md の4件と G-003 の承認

## 2026-11-29 G-1 業務固有の設定を domain.yaml に出す
- 目的: 別の業務（書類の種類・照合相手が違う）でも src/ を変えずに使えるようにする
- やったこと:
  - `domain.yaml`（新規）: オントロジーのパス・名前空間、判定対象の親クラスと種類、照合相手（root・クラス・番号スロット・リンク・データの置き場所）、
    モック抽出の表記→スロット、ルール候補の ID 系列と書き込み先
  - config が domain.yaml を読む。match / store / paths / shacl / loader / normalize / candidates / LLM（モック抽出・実 LLM の指示と抽出スキーマ）から貿易固有の記述を除いた
  - normalize: 種類ごとに写す項目を固定の一覧ではなくオントロジーのクラス定義から決める。列挙型の値は大文字小文字の違いを吸収（以前の incoterms の大文字化を一般化）
  - Makefile: オントロジーのファイル名を domain.yaml から取る
  - エンジンの前提として残したもの: 明細（lines）・区分別合計（charge_totals / ChargeAmount）・取引先・通貨・書類番号。語彙ファイル名（charge_types / parties / currencies）
- 評価: 変化なし（34件、一致率 1.000）。generated/ の差分なし
- テスト: エラーメッセージの文言変更（「請求書クラス」→「判定対象のクラス」）に合わせて1件の期待文言を直した

## 2026-11-29 G-2 テストをリポジトリ直下のサンプルから切り離す
- やったこと:
  - `tests/fixtures/sample-trade/`：サンプル一式（domain.yaml・ontology・vocab・rules・data/samples・eval）の固定データ
  - conftest: 固定データを一時ディレクトリにコピーし、INVOICE_AGENT_ROOT をそこに向け、generated/ をその場で作る
  - eval/run_eval.py と scripts/adopt/adopt_tools.py は INVOICE_AGENT_ROOT のプロジェクトを見る（未設定ならリポジトリ直下）
- 確認: 直下の data/samples・rules・eval/cases を退避した状態でも pytest 119件が通る（backlog N-7 を含む）
- 評価: 変化なし（34件、一致率 1.000）
- 気づいた課題: サンプルは直下と固定データの2か所にある。直下は make new-case（G-3）で消える前提

## 2026-11-29 G-3 make new-case（サンプルを消して新しい案件を始める）
- やったこと:
  - `scripts/new_case.py` と `make new-case NAME=<案件名>`（消す内容を表示して確認。YES=1 で確認なし）
    - 消す: data/samples、adoption の既存案件、eval/cases、rules のルールと候補、ontology の既存オントロジー、generated、取引先・明細区分の辞書の中身
    - 置く: templates/new_case/ のひな形（domain.yaml、最小オントロジー〔エンジンの前提＋判定対象 Target〕、空のルール、0件のベースライン、loop の記録、adoption/<案件名>/scope.yaml）
    - generated/ を作り直す
  - Makefile の mine / demo はサンプルのパスを決め打ちせず、MINE_FILES= / DEMO_FILES= で指定（既定はサンプルがあればそれ）
  - レビュー画面はサンプルがなくても起動する
  - tests/test_new_case.py（3件）: サンプルが消えること、空の状態でコンパイルと評価が通ること、ひな形の判定対象にルールYAMLを1件足すと src/ を変えずに判定が変わること
- 確認: リポジトリのコピーで make new-case → loop_check（ruff・pytest 122件・make gen 差分なし・評価 0件）が通る。コピーにサンプルの残りがないこと
- 評価: 変化なし（直下はまだサンプルのまま。34件、一致率 1.000）

## 2026-11-29 G-4 新しい案件の始め方を文書化
- README: 「新しい案件を始める」（テンプレートリポジトリ → make new-case → /adopt）、domain.yaml の説明、別の業務に使うときの前提
- CLAUDE.md: 構成に domain.yaml・adoption・new_case・tests/fixtures を追加。root は domain.yaml から決まること、別の業務でも src/ を変えないこと
- skill: adopt に「始める前に（make new-case）」、adopt-3 に domain.yaml の変更案、adopt-4 に合成データの置き場所と書式、adopt-1 にひな形
- 評価: 変化なし（34件、一致率 1.000）
- 人の作業として残るもの: GitHub でこのリポジトリを Template repository に設定する（設定画面の操作）
