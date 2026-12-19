#!/usr/bin/env python3
"""从 window_stride.csv / window_region.csv 生成汇总表与图。
用法: python3 summarize.py
"""
import csv, json, statistics, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = '../results'
TH = 200.0

def load(fn):
    rows = list(csv.DictReader(open(fn)))
    g = {}
    for r in rows:
        k = (int(r['train_step']), int(r['stride_pages']), int(r['probe']))
        g.setdefault(k, []).append(float(r['latency_cycles']))
    return g

g = load(f'{OUT}/window_stride.csv')
TS = [1, 2, 3, 4, 5, 6, 8, 10, 16]
SS = [1, 2, 3, 4, 8]

def hit(t, s, q):
    v = g[(t, s, q)]
    return sum(x < TH for x in v) / len(v) * 100, statistics.median(v), len(v)

# --- 汇总 CSV ---
with open(f'{OUT}/summary_stride.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['train_step', 'stride_pages', 'probe', 'probe_page_offset', 'trials',
                'hit_rate_pct', 'median_cycles'])
    for t in TS:
        for s in SS:
            for q in range(8):
                h, m, n = hit(t, s, q)
                w.writerow([t, s, q, q, n, round(h, 1), round(m, 1)])

# --- 窗口大小：命中率>=50% 的最远 q + 1；两次独立复测取最小值（保守） ---
g2 = load(f'{OUT}/window_stride_rep2.csv')

def window_of(gr, t, s):
    k = 0
    for q in range(8):
        v = gr[(t, s, q)]
        if sum(x < TH for x in v) / len(v) * 100 >= 50:
            k = q + 1
    return k

window = {(t, s): min(window_of(g, t, s), window_of(g2, t, s)) for t in TS for s in SS}

# --- 图 ---
fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
for ax, s in zip(axes[:2], [1, 3]):
    for t in [3, 4, 5, 6, 8, 10]:
        ys = [hit(t, s, q)[0] for q in range(8)]
        ax.plot(range(8), ys, marker='o', label=f'T={t}')
    ax.set_title(f'stride_pages={s} (step={s*4} KiB)')
    ax.set_xlabel('probe index q (page = (T+q)*step)')
    ax.set_ylabel('hit rate (<200 cyc), %')
    ax.set_ylim(-5, 105)
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)

ax = axes[2]
im = ax.imshow([[window[(t, s)] for s in SS] for t in TS],
               cmap='viridis', aspect='auto', vmin=0, vmax=8)
ax.set_xticks(range(len(SS)), [f's={s}' for s in SS])
ax.set_yticks(range(len(TS)), [f'T={t}' for t in TS])
ax.set_title('prefetch window (pages with hit rate >= 50%)')
for i, t in enumerate(TS):
    for j, s in enumerate(SS):
        ax.text(j, i, window[(t, s)], ha='center', va='center', fontsize=9,
                color='w' if window[(t, s)] < 4 else 'k')
fig.colorbar(im, ax=ax, shrink=.9)
fig.suptitle('Zen4 (Ryzen 9 8945HX) cross-page stride prefetch, single probe per trial', fontsize=11)
fig.tight_layout()
fig.savefig(f'{OUT}/stride_window.svg')
fig.savefig(f'{OUT}/stride_window.png', dpi=110)
json.dump({f'T{t}_s{s}': window[(t, s)] for t in TS for s in SS},
          open(f'{OUT}/stride_window.json', 'w'), indent=1)
print('window:', {f'T{t}_s{s}': window[(t, s)] for t in TS for s in SS})

# --- region 汇总 ---
gr = {}
for r in csv.DictReader(open(f'{OUT}/window_region.csv')):
    gr.setdefault((int(r['train_step']), int(r['probe'])), []).append(float(r['latency_cycles']))
pat = {0, 3, 7, 8, 12, 15, 19, 20, 27, 31, 36, 40, 45, 51, 57, 63}
with open(f'{OUT}/summary_region.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['line', 'trained', 't1_hit%', 't2_hit%', 't4_hit%', 't8_hit%'])
    for line in range(64):
        cells = []
        for t in (1, 2, 4, 8):
            v = gr[(t, line)]
            cells.append(round(sum(x < TH for x in v) / len(v) * 100, 1))
        w.writerow([line, int(line in pat)] + cells)

fig, ax = plt.subplots(figsize=(11, 3.6))
for t, c in zip([1, 2, 4, 8], ['#888', '#1f77b4', '#ff7f0e', '#d62728']):
    ax.plot(range(64), [sum(x < TH for x in gr[(t, l)]) / len(gr[(t, l)]) * 100 for l in range(64)],
            marker='.', lw=.9, label=f'T={t}', color=c)
for l in pat:
    ax.axvspan(l - .4, l + .4, color='green', alpha=.15)
ax.set_xlabel('line in 4 KiB page (green = explicitly trained)')
ax.set_ylabel('hit rate, %')
ax.set_title('region mode: only trained lines hit; whole-page region fill NOT observed')
ax.grid(alpha=.3)
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(f'{OUT}/region_lines.svg')
print('done')
