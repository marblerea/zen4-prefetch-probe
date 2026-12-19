#!/usr/bin/env python3
"""逐个 probe 单独测量：每个 trial 只探测一个 page/line，避免探测序列自己训练预取器。
用法: python3 run_window.py <cpu>
输出: ../results/window_stride.csv, ../results/window_region.csv
"""
import subprocess, sys, os, csv

CPU = sys.argv[1] if len(sys.argv) > 1 else '2'
EXE = './zen4_prefetch_probe'
OUT = '../results'
os.makedirs(OUT, exist_ok=True)

def run(args):
    r = subprocess.run(['taskset', '-c', CPU, EXE] + args,
                       capture_output=True, text=True, check=True)
    return list(csv.DictReader(r.stdout.splitlines()))

# ---------- A. 跨页 stride：每个 trial 只探测一个候选 page ----------
TRAINS = [1, 2, 3, 4, 5, 6, 8, 10, 16]
STRIDES = [1, 2, 3, 4, 8]
QS = list(range(8))
TRIALS = 300

rows = []
for t in TRAINS:
    for s in STRIDES:
        for q in QS:
            for rec in run(['--mode', 'stride', '--train-step', str(t),
                            '--stride-pages', str(s), '--probe', str(q),
                            '--trials', str(TRIALS)]):
                rows.append(rec)
with open(f'{OUT}/window_stride.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
print(f'window_stride.csv: {len(rows)} rows')

# ---------- B. 同页 region：每个 trial 只探测一个 line ----------
R_TRAINS = [1, 2, 4, 8]
rows = []
for t in R_TRAINS:
    for line in range(64):
        for rec in run(['--mode', 'region', '--train-step', str(t),
                        '--line-stride', '1', '--region-lines', '64',
                        '--probe', str(line), '--trials', str(TRIALS)]):
            rows.append(rec)
with open(f'{OUT}/window_region.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
print(f'window_region.csv: {len(rows)} rows')
