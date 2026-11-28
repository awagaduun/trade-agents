#!/usr/bin/env bash
# ループ1周の最後に必ず実行する検証。どれか1つでも失敗したら終了コード1。
#   1. ruff check
#   2. pytest
#   3. make gen で generated/ が変わらないこと（= 手編集されていない・生成し忘れがない）
#   4. 評価がベースラインより下がっていないこと
set -uo pipefail
cd "$(dirname "$0")/.."
export PYTHONWARNINGS=ignore::DeprecationWarning

fail=0
step() { printf '\n== %s\n' "$1"; }

step "ruff check"
uv run --quiet ruff check . || fail=1

step "pytest"
uv run --quiet pytest -q -p no:cacheprovider || fail=1

step "make gen（generated/ に差分が出ないこと）"
snapshot() { find generated -type f -print0 | sort -z | xargs -0 sha256sum; }
before="$(snapshot)"
if make --no-print-directory gen >/tmp/loop_check_gen.log 2>&1; then
  after="$(snapshot)"
  if [[ "$before" != "$after" ]]; then
    echo "generated/ が make gen で変わりました。手編集したか、ソースを変えて make gen を忘れています:"
    diff <(echo "$before") <(echo "$after") || true
    fail=1
  else
    echo "差分なし"
  fi
else
  cat /tmp/loop_check_gen.log
  fail=1
fi

step "requirements.txt が uv.lock と一致すること（Streamlit Community Cloud 用）"
if [[ -f requirements.txt ]]; then
  expected="$(uv export --quiet --no-dev --no-hashes --no-emit-project --format requirements-txt 2>/dev/null | grep -v '^#')"
  if [[ "$expected" != "$(grep -v '^#' requirements.txt)" ]]; then
    echo "requirements.txt が古いです。make requirements を実行してください"
    fail=1
  else
    echo "一致"
  fi
fi

step "評価（ベースライン比較）"
uv run --quiet python eval/run_eval.py --compare eval/baseline.json || fail=1

if [[ $fail -ne 0 ]]; then
  printf '\nloop_check: 失敗\n'
  exit 1
fi
printf '\nloop_check: OK\n'
