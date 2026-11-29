#!/usr/bin/env bash
# Usage: ./generate_instances.sh [out_dir]   (default out_dir: data/synthetic)

set -eu

ROOT="$(cd "$(dirname "$0")" && pwd)"
GENERATOR="$ROOT/src/generate_data.py"
OUT_DIR="${1:-$ROOT/data/synthetic}"
MIN_SIZE=1
MAX_SIZE=100
PER_SIZE=25

for size in $(seq "$MIN_SIZE" "$MAX_SIZE"); do
  for _ in $(seq 1 "$PER_SIZE"); do
    python3 "$GENERATOR" --size "$size" --out-dir "$OUT_DIR" > /dev/null
  done
  echo "size $size: $PER_SIZE instances"
done

echo "Done: $(( (MAX_SIZE - MIN_SIZE + 1) * PER_SIZE )) instances in $OUT_DIR"
