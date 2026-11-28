#!/usr/bin/env bash
# Claude Code の Stop フック。loop_check が通らなければ作業を終えさせない（終了コード2で差し戻す）。
input="$(cat)"
if echo "$input" | grep -q '"stop_hook_active"[[:space:]]*:[[:space:]]*true'; then
  exit 0  # 差し戻し後の2回目は通す（無限ループ防止）
fi
cd "$(dirname "$0")/.."
mkdir -p data/runtime
if ! bash scripts/loop_check.sh >data/runtime/loop_check.log 2>&1; then
  {
    echo "scripts/loop_check.sh が失敗しました。作業を終える前に直してください。"
    echo "直せない場合（3回直しても戻らない等）は loop/journal.md に記録し、人に判断を求めてください。"
    echo "--- ログの末尾 (data/runtime/loop_check.log) ---"
    tail -n 40 data/runtime/loop_check.log
  } >&2
  exit 2
fi
exit 0
