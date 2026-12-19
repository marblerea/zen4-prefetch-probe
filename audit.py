from pathlib import Path
import csv, statistics as st
from collections import defaultdict,Counter
root=Path(__file__).resolve().parent.parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
v1=read(root/'results/matrix_stride_runs.csv')
for t in ('3','4','8','12'):
    print('v1',t,[r['hit_rate'] for r in v1 if r['train']==t and r['stride_pages']=='1' and r['probe']=='0'])
with open(Path(__file__).with_name('audit.csv'),'w',newline='') as f:
    out=csv.writer(f)
    out.writerow('folder mode source T stride q role runs min200 avg200 max200'.split())
    for name,total in [('first',1248),('sources',4992)]:
        data=defaultdict(list)
        files=list((root/'v2/results'/name).glob('sample_*.csv'))
        for p in files:
            rows=read(p)
            assert len(rows)==300 and all(int(r['trial'])==i for i,r in enumerate(rows)),p
            keys={tuple(r[k] for k in ('mode','source','train_step','stride_pages','probe','role')) for r in rows}
            assert len(keys)==1
            key=keys.pop()
            data[key].append(sum(int(r['latency_cycles'])<200 for r in rows)/3)
        print(name,len(files),total,Counter(map(len,data.values())))
        for key,v in sorted(data.items()):
            out.writerow([name,*key,len(v),min(v),st.mean(v),max(v)])
            if key[0]=='stride' and key[3:5]==('1','0') and (key[1]=='load' or key[2]=='4'):
                print(key[1:3], [round(x,2) for x in v])
        print('region load',[(k[4],len(v)) for k,v in data.items() if k[:2]==('region','load') and k[-1]!='direct' and min(v)>55])
        print('none max',max(max(v) for k,v in data.items() if k[1]=='none'))
