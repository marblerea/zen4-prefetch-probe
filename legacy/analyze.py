#!/usr/bin/env python3
import csv, glob, statistics, sys
for fn in glob.glob(sys.argv[1] if len(sys.argv)>1 else 'results/*.csv'):
    rows=list(csv.DictReader(open(fn)))
    by={}
    for r in rows: by.setdefault(int(r['probe_line']),[]).append(float(r['latency_cycles']))
    med={k:statistics.median(v) for k,v in by.items()}
    base=statistics.median([x for v in by.values() for x in v])
    hits=[k for k,v in med.items() if v < 0.7*base]
    print(f'{fn}: baseline={base:.1f} cycles, low-latency lines={hits}')
