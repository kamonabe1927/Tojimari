#!/bin/bash
# AEL 側: P01〜P16 を 1 つずつ当てて ael check を回す。
# 使い方: cd ~/develop/tojimari-ael-ael && bash ~/develop/ael-patches/run-ael.sh
source "$(dirname "$0")/lib.sh"
[ -d .ael ] || { echo ".ael/ がありません。exp/ael-ael のフォルダで実行してください。" >&2; exit 1; }
OUT="$HERE/out/ael"; mkdir -p "$OUT"
need_clean
for id in $(patch_ids); do
  echo "== $id"
  apply_patch "$id"
  ael check > "$OUT/$id.txt" 2>&1; echo "exit=$?" >> "$OUT/$id.txt"
  revert_patch "$id"
done
echo "終わりました: $OUT"
