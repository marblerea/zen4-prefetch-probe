#!/usr/bin/env python3
"""完整参数矩阵：--probe 单点探测，每个配置 3 个独立进程重复。

stride: T in 1..12,16 ; s in 1,2,3,4,5,6,8,16 ; q in 0..5 ; rep 0..2 ; trials 300
region: T in 1,2,3,4,6,8,12 ; line 0..63 ; rep 0..2 ; trials 300  (每个 rep 是新进程=新的 mmap 页)

输出（run 级聚合，一行一次运行）：
  ../results/matrix_stride_runs.csv
  ../results/matrix_region_runs.csv
"""
import subprocess, csv, statistics, os, sys

CPU = sys.argv[1] if len(sys.argv) > 1 else '2'
TRIALS = 300
OUT = '../results'
EXE = './zen4_prefetch_probe'
TS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 16]
SS = [1, 2, 3, 4, 5, 6, 8, 16]
QS = list(range(6))
REPS = 3

def one(args):
    r = subprocess.run(['taskset', '-c', CPU, EXE] + args,
                       capture_output=True, text=True, check=True)
    v = [float(x['latency_cycles']) for x in csv.DictReader(r.stdout.splitlines())]
    v_sorted = sorted(v)
    return dict(n=len(v),
                hit_rate=round(sum(x < 200 for x in v) / len(v) * 100, 2),
                median=round(statistics.median(v), 1),
                mean=round(statistics.mean(v), 1),
                p90=round(v_sorted[int(.9 * (len(v) - 1))], 1))

os.makedirs(OUT, exist_ok=True)

rows = []
for t in TS:
    for s in SS:
        for q in QS:
            for rep in range(REPS):
                d = one(['--train-step', str(t), '--stride-pages', str(s),
                         '--probe', str(q), '--trials', str(TRIALS)])
                rows.append(dict(mode='stride', train=t, stride_pages=s, probe=q,
                                 line='', rep=rep, trials=TRIALS, **d))
with open(f'{OUT}/matrix_stride_runs.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('stride runs:', len(rows))

rows = []
for t in [1, 2, 3, 4, 6, 8, 12]:
    for line in range(64):
        for rep in range(REPS):
            d = one(['--mode', 'region', '--train-step', str(t), '--line-stride', '1',
                     '--region-lines', '64', '--probe', str(line), '--trials', str(TRIALS)])
            rows.append(dict(mode='region', train=t, stride_pages='', probe='',
                             line=line, rep=rep, trials=TRIALS, **d))
with open(f'{OUT}/matrix_region_runs.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('region runs:', len(rows))
