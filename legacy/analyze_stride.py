#!/usr/bin/env python3
import csv, glob, statistics, sys
THRESH = 200.0
files = glob.glob(sys.argv[1] if len(sys.argv)>1 else '*.csv')
if not files:
    print('no csv files'); raise SystemExit(1)
for fn in files:
    rows=list(csv.DictReader(open(fn)))
    if not rows: continue
    groups={}
    for r in rows:
        q=int(r['probe']); groups.setdefault(q,[]).append(float(r['latency_cycles']))
    print(f'\n{fn}')
    print('probe\tpage\tmedian\thit_rate\tstatus')
    hits=0
    for q in sorted(groups):
        vals=groups[q]; med=statistics.median(vals); rate=sum(v<THRESH for v in vals)/len(vals)
        page=int(next(r['probe_page'] for r in rows if int(r['probe'])==q))
        ok=rate>=0.5 and med<THRESH
        hits += ok
        print(f'{q}\t{page}\t{med:.1f}\t{rate*100:.1f}%\t{"PREFETCH" if ok else "MISS"}')
    print(f'prefetched probe points: {hits}/{len(groups)} (threshold={THRESH:.0f} cycles)')
