"""V8. Direct loads only, optional Linux Zen 4 PMU group."""
import argparse, csv, errno, hashlib, itertools, os, platform, random, shutil
import statistics as st
import subprocess as sp
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ('none','load','t0','t1','t2')
PREV = ('none','load','t0')
GAPS = (0,3000)
REPS = 12
EVENTS = ['dispatch','l2_request','demand_l2']
FIELDS = ['rep','previous','source','gap','n','pmu_status',*EVENTS,
          'median','rate200','first50','last50']


def decode(raw,rep,prev,src,gap,ref=False):
    head,*body=raw.decode('ascii').splitlines()
    a,b,g,n,error,*counts=head.split(',')
    n=int(n)
    if (a,b,int(g),n)!=(prev,src,gap,32768 if ref else 300) or len(counts)!=3:
        raise ValueError('wrong job')
    if int(error):
        status=errno.errorcode.get(int(error),error)
        if any(counts):
            raise ValueError('invalid missing counters')
    else:
        status='ok'
        counts=[int(x)/n for x in counts]
    ticks=list(map(int,body))
    if len(ticks)!=(0 if ref else n) or any(t<0 for t in ticks):
        raise ValueError('invalid latency samples')
    def rate(v):
        return sum(t<200 for t in v)/len(v)
    stats=['']*4 if ref else [st.median(ticks),rate(ticks),rate(ticks[:50]),rate(ticks[-50:])]
    return dict(zip(FIELDS,[rep,prev,'reference' if ref else src,gap,n,status,*counts,*stats]))


def summarize(rows):
    idx={(r['rep'],r['previous'],r['source'],r['gap']):r for r in rows}
    if len(idx)!=len(rows) or len(rows)!=REPS*(1+len(PREV)*len(SRC)*len(GAPS)):
        raise ValueError('duplicate or missing jobs')
    for prev,src,gap in itertools.product(PREV,SRC,GAPS):
        valid=[]
        paired=[]
        for i in range(REPS):
            r=idx[i,prev,src,gap]
            cold=idx[i,prev,'none',gap]
            hot=idx[i,prev,'load',gap]
            t0=idx[i,prev,'t0',gap]
            ref=idx[i,'none','reference',0]
            if cold['rate200']>.05 or hot['rate200']<.95 or t0['rate200']<.95:
                continue
            valid.append(r)
            if all(z['pmu_status']=='ok' for z in (ref,r,cold,t0)) and (
                    ref['demand_l2']>.5 and t0['dispatch']>.8 and cold['dispatch']<.1):
                paired.append([r[k]-cold[k] for k in EVENTS])
        def avg(k):
            return st.mean(r[k] for r in valid) if valid else ''
        yield [prev,src,gap,len(valid),avg('rate200'),avg('first50'),avg('last50'),
               len(paired),*([st.mean(c) for c in zip(*paired)] if paired else ['']*3)]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--cpu',type=int)
    p.add_argument('--no-pmu',action='store_true')
    a=p.parse_args()
    if platform.system()!='Linux' or platform.machine()!='x86_64':
        p.error('Linux x86_64 required')
    allowed=os.sched_getaffinity(0)
    cpu=min(allowed) if a.cpu is None else a.cpu
    if cpu not in allowed:
        p.error('CPU unavailable')
    d=a.folder.resolve()
    d.mkdir(parents=True,exist_ok=False)
    raw=d/'raw'
    raw.mkdir()
    exe=d/'direct8'
    cmd=['cc','-O2','-Wall','-Wextra','-std=gnu11','direct8.c','-o',str(exe)]
    sp.run(cmd,cwd=ROOT,check=True)
    syscpu=Path('/sys/devices/system/cpu')/f'cpu{cpu}'
    def info(path):
        return path.read_text().strip() if path.is_file() else 'unknown'
    with (d/'environment.txt').open('x') as f:
        print(platform.uname(),cpu,cmd,a.no_pmu,hashlib.sha256(exe.read_bytes()).hexdigest(),file=f)
        for path in [Path('/sys/class/dmi/id/bios_version'),Path('/proc/sys/kernel/perf_event_paranoid'),
                     *[syscpu/name for name in ['microcode/version','topology/thread_siblings_list',
                       'cpufreq/scaling_governor','cpufreq/scaling_cur_freq']]]:
            print(path,info(path),file=f)
        for command in (['cc','--version'],['lscpu']):
            sp.run(command,stdout=f,check=True)
    if shutil.which('objdump'):
        (d/'assembly.txt').write_bytes(sp.check_output(['objdump','-d',str(exe)]))
    rows=[]
    with (d/'direct8.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS)
        w.writeheader()
        for rep in range(REPS):
            jobs=[(*j,False) for j in itertools.product(PREV,SRC,GAPS)]
            random.Random(88+rep).shuffle(jobs)
            for prev,src,gap,ref in [('none','none',0,True),*jobs]:
                args=[cpu,SRC.index(prev),SRC.index(src),gap,int(not a.no_pmu),int(ref)]
                b=sp.check_output([str(exe),*map(str,args)])
                (raw/f'{len(rows):04}_{rep}_{prev}_{src}_{gap}_{int(ref)}.txt').write_bytes(b)
                r=decode(b,rep,prev,src,gap,ref)
                rows.append(r)
                w.writerow(r)
    with (d/'comparison.csv').open('x',newline='') as f:
        w=csv.writer(f)
        w.writerow(['previous','source','gap','valid_reps','rate200','first50','last50',
                    'pmu_pairs',*['delta_'+k for k in EVENTS]])
        w.writerows(summarize(rows))
    print('PMU status:',sorted({r['pmu_status'] for r in rows}))
    print(d/'direct8.csv',d/'comparison.csv')


if __name__=='__main__':
    main()
