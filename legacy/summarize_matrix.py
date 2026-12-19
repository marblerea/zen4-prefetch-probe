#!/usr/bin/env python3
"""汇总 matrix_stride_runs.csv / matrix_region_runs.csv：可复现性标记 + 表 + 图。
输出：matrix_stride_agg.csv, matrix_window.csv, matrix_region_agg.csv,
      matrix_window_heatmap.svg/png, matrix_curves.svg/png, matrix_region.svg/png,
      matrix_new_vs_old.csv
"""
import csv, json, statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OUT = '../results'
TH = 200.0

srows = list(csv.DictReader(open(f'{OUT}/matrix_stride_runs.csv')))
g = {}
for r in srows:
    g.setdefault((int(r['train']), int(r['stride_pages']), int(r['probe'])), {})[int(r['rep'])] = \
        float(r['hit_rate'])

TS = sorted({int(r['train']) for r in srows})
SS = sorted({int(r['stride_pages']) for r in srows})
QS = sorted({int(r['probe']) for r in srows})

def cls(h):
    return h >= 50

agg = []
for t in TS:
    for s in SS:
        for q in QS:
            hs = [g[(t, s, q)][r] for r in range(3)]
            spread = max(hs) - min(hs)
            same = len({cls(h) for h in hs}) == 1
            repro = same and spread <= 20
            agg.append(dict(train=t, stride_pages=s, probe=q,
                            hit_mean=round(statistics.mean(hs), 1),
                            hit_min=round(min(hs), 1), hit_max=round(max(hs), 1),
                            spread=round(spread, 1),
                            median=round(statistics.mean([float(r['median']) for r in srows
                                                          if int(r['train']) == t and int(r['stride_pages']) == s
                                                          and int(r['probe']) == q]), 1),
                            status=('HIT' if same and hs[0] >= 50 else 'MISS' if same else 'UNSTABLE'),
                            reproducible=int(repro)))
with open(f'{OUT}/matrix_stride_agg.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(agg[0].keys())); w.writeheader(); w.writerows(agg)


def win(hs):
    k = 0
    for q in QS:
        if hs[q] >= 50:
            k = q + 1
    return k


wrows = []
for t in TS:
    for s in SS:
        per = [win([g[(t, s, q)][r] for q in QS]) for r in range(3)]
        consistent = len(set(per)) == 1
        wrows.append(dict(train=t, stride_pages=s, win_r1=per[0], win_r2=per[1], win_r3=per[2],
                          window=statistics.median(per), reproducible=int(consistent)))
with open(f'{OUT}/matrix_window.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(wrows[0].keys())); w.writeheader(); w.writerows(wrows)

old = json.load(open(f'{OUT}/stride_window.json'))
cmp_rows = []
for r in wrows:
    key = f"T{r['train']}_s{r['stride_pages']}"
    if key in old:
        cmp_rows.append(dict(train=r['train'], stride_pages=r['stride_pages'],
                             old_window=old[key], new_window=r['window'],
                             new_per_rep=f"{r['win_r1']}/{r['win_r2']}/{r['win_r3']}",
                             same_as_old=int(old[key] == r['window']),
                             new_reproducible=r['reproducible']))
with open(f'{OUT}/matrix_new_vs_old.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(cmp_rows[0].keys())); w.writeheader(); w.writerows(cmp_rows)

# ---------------- 图 1：窗口热力图 ----------------
winmap = {(r['train'], r['stride_pages']): r for r in wrows}
fig, ax = plt.subplots(figsize=(9, 6.4))
data = [[winmap[(t, s)]['window'] for s in SS] for t in TS]
im = ax.imshow(data, cmap='viridis', vmin=0, vmax=6, aspect='auto')
ax.set_xticks(range(len(SS)), [f's={s}' for s in SS])
ax.set_yticks(range(len(TS)), [f'T={t}' for t in TS])
for i, t in enumerate(TS):
    for j, s in enumerate(SS):
        r = winmap[(t, s)]
        txt = f"{r['win_r1']}/{r['win_r2']}/{r['win_r3']}"
        ax.text(j, i, f"{r['window']}\n{txt}", ha='center', va='center', fontsize=7.5,
                color='w' if r['window'] < 3 else 'k')
        if not r['reproducible']:
            ax.add_patch(Rectangle((j - .5, i - .5), 1, 1, fill=False, ec='red', lw=2.2))
ax.set_title('prefetch window (pages with hit rate >= 50%), 3 independent runs\n'
             'red box = the 3 runs disagree', fontsize=10)
fig.colorbar(im, ax=ax, shrink=.85, label='window (pages)')
fig.tight_layout()
fig.savefig(f'{OUT}/matrix_window_heatmap.svg')
fig.savefig(f'{OUT}/matrix_window_heatmap.png', dpi=110)

# ---------------- 图 2：命中率-探测序号曲线 ----------------
fig, axes = plt.subplots(1, 4, figsize=(17, 4), sharey=True)
for ax, s in zip(axes, [1, 3, 5, 16]):
    for t in [4, 6, 8, 10, 12]:
        ys = [statistics.mean([g[(t, s, q)][r] for r in range(3)]) for q in QS]
        ax.errorbar(QS, ys, fmt='-o', ms=4, capsize=3, label=f'T={t}')
    ax.set_title(f's={s} ({s*4} KiB step)')
    ax.set_xlabel('probe index q')
    ax.grid(alpha=.3)
    ax.set_ylim(-5, 105)
axes[0].set_ylabel('hit rate (<200 cyc), %')
axes[0].legend(fontsize=8)
fig.suptitle('cross-page stride prefetch, mean of 3 runs (error bar = min..max)', fontsize=11)
fig.tight_layout()
fig.savefig(f'{OUT}/matrix_curves.svg')
fig.savefig(f'{OUT}/matrix_curves.png', dpi=110)

# ---------------- 图 3：region ----------------
rr = list(csv.DictReader(open(f'{OUT}/matrix_region_runs.csv')))
rg = {}
for r in rr:
    rg.setdefault((int(r['train']), int(r['line'])), {})[int(r['rep'])] = float(r['hit_rate'])
RT = sorted({int(r['train']) for r in rr})
pat = {0, 3, 7, 8, 12, 15, 19, 20, 27, 31, 36, 40, 45, 51, 57, 63}
agg_r = []
for t in RT:
    for line in range(64):
        hs = [rg[(t, line)][r] for r in range(3)]
        agg_r.append(dict(train=t, line=line, trained=int(line in pat),
                          hit_mean=round(statistics.mean(hs), 1),
                          hit_min=round(min(hs), 1), hit_max=round(max(hs), 1),
                          spread=round(max(hs) - min(hs), 1),
                          reproducible=int(max(hs) - min(hs) <= 20 and len({cls(h) for h in hs}) == 1)))
with open(f'{OUT}/matrix_region_agg.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(agg_r[0].keys())); w.writeheader(); w.writerows(agg_r)

fig, ax = plt.subplots(figsize=(12, 4))
for t in RT:
    ys = [statistics.mean([rg[(t, l)][r] for r in range(3)]) for l in range(64)]
    lo = [min(rg[(t, l)][r] for r in range(3)) for l in range(64)]
    hi = [max(rg[(t, l)][r] for r in range(3)) for l in range(64)]
    ax.plot(range(64), ys, marker='.', lw=.9, label=f'T={t}')
    ax.fill_between(range(64), lo, hi, alpha=.15)
for l in pat:
    ax.axvspan(l - .4, l + .4, color='green', alpha=.12)
ax.set_xlabel('line in 4 KiB page (green = trained)')
ax.set_ylabel('hit rate, %')
ax.set_title('region mode, single-line probe, 3 runs (shaded = min..max)')
ax.grid(alpha=.3)
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(f'{OUT}/matrix_region.svg')

# 打印摘要
print('== window (pages, 3 runs) ==')
print('T\\s ' + ''.join(f'{s:>10d}' for s in SS))
for t in TS:
    print(f'{t:>3d} ' + ''.join(
        f"{winmap[(t, s)]['window']:>5d}{'' if winmap[(t, s)]['reproducible'] else '!':<5s}" for s in SS))
print('\n不可复现的 (T,s) 格子:',
      [(t, s) for t in TS for s in SS if not winmap[(t, s)]['reproducible']])
print('\n与旧窗口不同的格子:',
      [(r['train'], r['stride_pages'], r['old_window'], r['new_window'])
       for r in cmp_rows if not r['same_as_old']])
print('region 不可复现的 line 数/总数:',
      sum(1 for r in agg_r if not r['reproducible']), '/', len(agg_r))
