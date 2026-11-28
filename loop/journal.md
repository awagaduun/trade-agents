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
