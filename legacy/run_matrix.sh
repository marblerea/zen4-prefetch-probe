#!/usr/bin/env bash
set -euo pipefail
CPU=${CPU:-0}; TRIALS=${TRIALS:-1000}; mkdir -p results; make
for src in load store t0 t1 t2 nta w; do
  for pat in stride region; do
    for train in 1 2 4 8 16; do
      ./zen4_prefetch_probe --cpu "$CPU" --source "$src" --pattern "$pat" --train "$train" --stride 1 --lines 64 --trials "$TRIALS" --output "results/${src}_${pat}_train${train}.csv"
    done
  done
done
