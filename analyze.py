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
    v4=meta.get('version') in (4,5,6)
    import hashlib
    checks={}
    if v4:
        for line in (folder/'checksums.tsv').read_text().splitlines():
            name,sha,stamp=line.split()
            checks[name]=sha
    def verify(path):
        if v4 and hashlib.sha256(path.read_bytes()).hexdigest()!=checks.get(path.name):
            raise ValueError(f'hash mismatch: {path}')
    verify(folder/'calibration.csv')
    drift=[(0,lo,hi,cut)]
    transitions=defaultdict(Counter)
    for i,job in enumerate(jobs):
        if v4 and i and i%500==0:
            cp=folder/f'cal_{i}.csv'
            verify(cp)
            block=read(cp)
            h,c=[sorted(int(r['latency_cycles']) for r in block if r['role']==role)
                 for role in ('hot','cold')]
            if len(h)!=500 or len(c)!=500 or h[475]>=c[25]: raise ValueError(f'invalid calibration {i}')
            drift.append((i,h[475],c[25],(h[475]+c[25])/2))

        path=folder/f'sample_{i:06}.csv.gz'
        verify(path)
        with gzip.open(path,'rt',newline='') as f: rows=list(csv.DictReader(f))
        n=meta['trials']
        if len(rows)!=n: raise ValueError(f'incomplete: {path}')
        src,m,t,s,q,v,rep,policy=job[:8]
        arm=job[8] if v4 else "standard"
        expected=[src,m,t,s if m=='stride' else 0,q,v,rep,policy,meta['cpu']]
        cols='source mode train_step stride_pages probe variant rep policy cpu'.split()
        signature=dict(zip(cols,map(str,expected)))
        pos=0
        prev=-1
        if v4: signature['arm']=arm
        for j,row in enumerate(rows):
            if int(row['trial'])!=j or any(row[k]!=x for k,x in signature.items()):
                raise ValueError(f'wrong sample {path}, row {j}')
            if v4:
                base=int(row['base_page'])
                pos=pos+1 if base==prev else 1
                phase='first' if not j else 'repeat' if base==prev else 'switch'
                if (int(row['prev_page']),row['transition'],int(row['run_pos']))!=(prev,phase,pos):
                    raise ValueError(f'bad transition {path} trial {j}')
                prev=base
                if m=='stride' and q==0 and arm=='standard':
                    ticks=int(row['latency_cycles'])
                    for bucket in (phase,'position_'+str(min(pos,16))):
                        counts=transitions[t,s,src,policy,rep,bucket]
                        counts['n']+=1
                        counts['fast']+=ticks<cut
        bases=Counter(int(row['base_page']) for row in rows)
        if (policy in ('blocked','shuffled') or policy.startswith('run')) and bases!={k*97:n//4 for k in range(4)}:
            raise ValueError('unmatched bases')
        if policy=='fixed' and set(bases)!={0}: raise ValueError('wrong fixed base')
        role=rows[0]['role']
        if any(row['role']!=role for row in rows): raise ValueError(f'mixed roles {path}')
        if m in ('same','transfer'):
            from spatial import validate
            validate(rows,src,q,v,arm)
        key=(m,t,s if m=='stride' else 0,q,v,src,policy,arm)
        vals=[int(r['latency_cycles']) for r in rows]
        data[key][rep]=(role,sum(x<cut for x in vals)/n,sum(x<200 for x in vals)/n,st.median(vals),sum(x<drift[-1][3] for x in vals)/n)
    if not data: raise ValueError('no samples')
    def diff(key,other):
        a,b=data[key],data.get(other,{})
        if a.keys()!=b.keys(): return ''
        return round(100*st.mean(a[j][1]-b[j][1] for j in a),3)
    with (folder/'transitions.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('T s source policy rep phase n fast rate wilson_low wilson_high'.split())
        for key,row in sorted(transitions.items()):
            n=row['n']
            x=row['fast']/n
            z=1.96
            center=(x+z*z/(2*n))/(1+z*z/n)
            half=z*(x*(1-x)/n+z*z/(4*n*n))**.5/(1+z*z/n)
            out.writerow([*key,n,row['fast'],x,max(0,center-half),min(1,center+half)])
    with (folder/'drift.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['job','hot95','cold05','threshold'])
        out.writerows(drift)
    groups=defaultdict(dict)
    with (folder/'summary.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('mode T s q variant source policy arm role runs threshold fast_rate min max rate200 median_of_medians status vs_none_pp vs_fixed_pp vs_blocked_pp vs_original_pp local_rate vs_broken_pp vs_off_pp vs_anchor_pp'.split())
        for key,byrep in sorted(data.items()):
            m,t,s,q,v,src,pol,arm=key
            roles,rates,old,med,local=zip(*byrep.values())
            if len(set(roles))!=1: raise ValueError('inconsistent role')
            role=roles[0]
            status='direct' if role=='direct' else classify(rates)
            if arm=="standard": groups[m,t,s,v,src,pol][q]=status
            other=(m,t,s,q,0,src,pol,arm)
            out.writerow([*key,role,len(rates),cut,st.mean(rates),min(rates),max(rates),st.mean(old),
                          st.median(med),status,diff(key,(*key[:5],'none',pol,arm)),
                          diff(key,(*key[:-2],'fixed',arm)),diff(key,(*key[:-2],'blocked',arm)),
                          diff(key,other) if v and role!='direct' and data.get(other,{}).get(0,[''])[0]!='direct' else '',
                          st.mean(local),
                          diff(key,(*key[:-1],'broken')) if arm=='standard' else '',
                          diff(key,(*key[:-1],'off')) if arm=='standard' else '',
                          diff(key,(m,t,s,q,0,src,pol,'anchor')) if arm=='standard' and m=='replay' and q else ''])
    if v4:
        # Keep process repetitions separate. Blank means the contrast is not observed.
        with (folder/'contrasts.csv').open('w',newline='') as f:
            out=csv.writer(f)
            out.writerow('mode T s source policy rep measure pairs delta_pp'.split())
            effects=defaultdict(list)
            for (t,s,src,pol,rep,bucket),a in sorted(transitions.items()):
                if bucket!='switch': continue
                b=transitions.get((t,s,src,pol,rep,'repeat'))
                if b:
                    out.writerow(['stride',t,s,src,pol,rep,'switch_minus_repeat','',
                                  round(100*(a['fast']/a['n']-b['fast']/b['n']),3)])
            for (m,t,s,q,v,src,pol,arm),byrep in data.items():
                if arm!='standard' or m!='replay' or q<=1: continue
                opposite=data.get((m,t,s,q,1-v,src,pol,'standard'),{})
                anchor=data.get((m,t,s,q,0,src,pol,'anchor'),{})
                for rep,row in byrep.items():
                    if row[0]!='footprint' or rep not in opposite or opposite[rep][0]!='candidate': continue
                    prefix=(m,t,s,src,pol,rep)
                    effects[prefix+('trained_minus_untrained',)].append(row[1]-opposite[rep][1])
                    if rep in anchor:
                        effects[prefix+('trained_minus_anchor',)].append(row[1]-anchor[rep][1])
            for key,vals in sorted(effects.items()):
                out.writerow([*key,len(vals),round(100*st.mean(vals),3)])
    with (folder/'windows.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow('T s source policy prefix later_fast'.split())
        for (m,t,s,v,src,pol),points in sorted(groups.items()):
            if m=='stride':
                size,far=window(points)
                out.writerow([t,s,src,pol,size,far])
                if t==4 and s==1 and src=='load': print('T4 s1 load',pol,size,points.get(0))
    if any(key[0] in ('same','transfer') for key in data):
        from spatial import report
        report(folder,data)
        if meta.get('version')==6:
            from review import write_review
            write_review(folder)
    print(folder/'summary.csv')
if __name__=='__main__': analyze(sys.argv[1])
