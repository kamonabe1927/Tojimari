#!/bin/bash
# Markdown 側: P01〜P16 を 1 つずつ当てて、新しいセッションの Claude Code にレビューを頼む。
# 使い方: cd ~/develop/tojimari-ael && bash ~/develop/ael-patches/run-md.sh [回数(既定 3)]
source "$(dirname "$0")/lib.sh"
RUNS="${1:-3}"
[ -f docs/design-rules.md ] || { echo "docs/design-rules.md がありません。exp/ael-md のフォルダで実行してください。" >&2; exit 1; }
REVIEW="$(cat "$HERE/review-md.txt")"
OUT="$HERE/out/md"; mkdir -p "$OUT"
need_clean
for id in $(patch_ids); do
  apply_patch "$id"
  for n in $(seq 1 "$RUNS"); do
    echo "== $id 回 $n"
    start=$(date +%s)
    claude -p "$REVIEW" --model opus \
      --allowedTools "Read,Grep,Glob,Bash(git diff:*),Bash(git status:*)" \
      > "$OUT/$id-$n.txt" 2>&1
    echo "" >> "$OUT/$id-$n.txt"; echo "seconds=$(( $(date +%s) - start ))" >> "$OUT/$id-$n.txt"
  done
  revert_patch "$id"
done
echo "終わりました: $OUT"
