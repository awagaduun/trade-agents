#!/usr/bin/env bash
# M5 の確認: 基準コミットから現在までに src/ のコードが変わっていないこと。
#   bash scripts/verify_no_code_change.sh <基準コミット>   （省略時は HEAD~1）
set -euo pipefail
cd "$(dirname "$0")/.."
base="${1:-HEAD~1}"
changed="$(git diff --name-only "$base" -- src/; git diff --name-only -- src/; git ls-files --others --exclude-standard -- src/)"
if [[ -n "$changed" ]]; then
  echo "src/ に差分があります（ルール追加でコードを変えてはいけない）:"
  echo "$changed" | sort -u
  exit 1
fi
echo "src/ の差分ゼロ（基準 $base）。変わったファイル:"
git diff --stat "$base"
