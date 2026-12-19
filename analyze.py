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
    import gzip,json
    from collections import Counter
    meta=json.loads((folder/'manifest.json').read_text())
    jobs=meta['jobs']
    if len(set(map(tuple,jobs)))!=len(jobs): raise ValueError('duplicate job')
    if len(list(folder.glob('sample_*.csv.gz')))!=len(jobs): raise ValueError('incomplete matrix')
    for i,job in enumerate(jobs):
        path=folder/f'sample_{i:06}.csv.gz'
        with gzip.open(path,'rt',newline='') as f: rows=list(csv.DictReader(f))
        n=meta['trials']
        if len(rows)!=n: raise ValueError(f'incomplete: {path}')
        src,m,t,s,q,v,rep,policy=job
        expected=[src,m,t,s if m=='stride' else 0,q,v,rep,policy,meta['cpu']]
        cols='source mode train_step stride_pages probe variant rep policy cpu'.split()
        signature=dict(zip(cols,map(str,expected)))
        for j,row in enumerate(rows):
            if int(row['trial'])!=j or any(row[k]!=x for k,x in signature.items()):
                raise ValueError(f'wrong sample {path}, row {j}')
        bases=Counter(int(row['base_page']) for row in rows)
        if policy in ('blocked','shuffled') and bases!={k*97:n//4 for k in range(4)}:
            raise ValueError('unmatched bases')
        if policy=='fixed' and set(bases)!={0}: raise ValueError('wrong fixed base')
        role=rows[0]['role']
        key=(m,t,s if m=='stride' else 0,q,v,src,policy)
        vals=[int(r['latency_cycles']) for r in rows]
        data[key][rep]=(role,sum(x<cut for x in vals)/n,sum(x<200 for x in vals)/n,st.median(vals))
    if not data: raise ValueError('no samples')
    def diff(key,other):
        a,b=data[key],data.get(other,{})
        if a.keys()!=b.keys(): return ''
        return round(100*st.mean(a[j][1]-b[j][1] for j in a),3)
    groups=defaultdict(dict)
    with (folder/'summary.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('mode T s q variant source policy role runs threshold fast_rate min max rate200 median_of_medians status vs_none_pp vs_fixed_pp vs_blocked_pp vs_original_pp'.split())
        for key,byrep in sorted(data.items()):
            m,t,s,q,v,src,pol=key
            roles,rates,old,med=zip(*byrep.values())
            if len(set(roles))!=1: raise ValueError('inconsistent role')
            role=roles[0]
            status='direct' if role=='direct' else classify(rates)
            groups[m,t,s,v,src,pol][q]=status
            other=(m,t,s,q,0,src,pol)
            out.writerow([*key,role,len(rates),cut,st.mean(rates),min(rates),max(rates),st.mean(old),
                          st.median(med),status,diff(key,(*key[:5],'none',pol)),
                          diff(key,(*key[:-1],'fixed')),diff(key,(*key[:-1],'blocked')),
                          diff(key,other) if v and role!='direct' and data.get(other,{}).get(0,[''])[0]!='direct' else ''])
    with (folder/'windows.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('T s source policy prefix later_fast'.split())
        for (m,t,s,v,src,pol),points in sorted(groups.items()):
            if m=='stride':
                size,far=window(points)
                out.writerow([t,s,src,pol,size,far])
                if t==4 and s==1 and src=='load': print('T4 s1 load',pol,size,points.get(0))
    print(folder/'summary.csv')
if __name__=='__main__': analyze(sys.argv[1])
