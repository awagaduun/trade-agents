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
