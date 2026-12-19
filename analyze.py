import csv, sys, statistics as st
from pathlib import Path
from collections import defaultdict

def classify(rates):
    if len(rates)<3: return 'single/partial'
    if max(rates)-min(rates)>.20000001: return 'unstable'
    if min(rates)>.55: return 'fast'
    if max(rates)<.45: return 'slow'
    return 'border'

def window(points):
    k=0
    while points.get(k)=='fast': k+=1
    stop=points.get(k,'range-end/gap')
    return ('=' if stop=='slow' else '>=')+str(k),[q for q in sorted(points) if q>k and points[q]=='fast']

def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    if not rows: raise ValueError(f'empty: {path}')
    return rows

def analyze(folder):
    folder=Path(folder)
    cal=read(folder/'calibration.csv')
    hot,cold=[sorted(int(r['latency_cycles']) for r in cal if r['role']==label)
              for label in ('hot','cold')]
    if min(len(hot),len(cold))<50: raise ValueError('insufficient calibration')
    lo,hi=hot[int(.95*len(hot))],cold[int(.05*len(cold))]
    print('hot P95',lo,'cold P05',hi)
    if lo>=hi: raise ValueError('overlapping calibration, no classification')
    cut=(lo+hi)/2
    print('threshold',cut,'TSC ticks')
    data=defaultdict(dict)
    files=sorted(folder.glob('sample_*.csv'))
    manifest=folder/'expected.txt'
    trials=None
    if manifest.exists():
        count,trials=map(int,manifest.read_text().split())
        if len(files)!=count: raise ValueError('incomplete matrix')
    for path in files:
        rows=read(path)
        if trials and (len(rows)!=trials or any(int(r['trial'])!=i for i,r in enumerate(rows))): raise ValueError(f'incomplete trial sequence: {path}')
        if len({r['probe'] for r in rows})!=1: raise ValueError('mixed probes')
        r=rows[0]
        key=tuple(r[k] for k in 'mode source train_step stride_pages line_stride region_lines cpu rotate'.split())
        q=int(r['probe'])
        vals=[int(v['latency_cycles']) for v in rows]
        role=r['role']
        rates=[sum(x<t for x in vals)/len(vals) for t in (cut,200)]
        cell=data[key].setdefault(q,[role,[],[],[]])
        cell[1].append(rates[0]); cell[2].append(rates[1]); cell[3].extend(vals)
    if not data: raise ValueError('no samples')
    with (folder/'summary.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('mode source T s line_stride region_lines cpu rotate q role runs n median_ticks threshold fast_rate min max rate200 status'.split())
        for key,cells in sorted(data.items()):
            points={}
            for q,(role,rates,old,vals) in sorted(cells.items()):
                label='direct' if role=='direct' else classify(rates)
                points[q]=label
                out.writerow([*key,q,role,len(rates),len(vals),st.median(vals),cut,
                              st.mean(rates),min(rates),max(rates),st.mean(old),label])
            if key[0]=='stride':
                size,far=window(points)
                print(*key[:4],'prefix',size,'later fast',far)
            else:
                print(*key[:3],'fast excluding direct',[q for q,v in points.items() if v=='fast'])
if __name__=='__main__': analyze(sys.argv[1])
