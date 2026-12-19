import argparse,subprocess as sp,os,platform,random,sys
from pathlib import Path
from analyze import analyze

p=argparse.ArgumentParser()
p.add_argument('folder',type=Path)
p.add_argument('--cpu',type=int,default=None)
p.add_argument('--trials',type=int,default=300)
p.add_argument('--reps',type=int,default=3)
p.add_argument('--sources',nargs='+',default=['load','none'])
p.add_argument('--bios',default='unknown')
p.add_argument('--bases',nargs='+',default=['fixed','rotate','blocked','shuffled'],choices=['fixed','rotate','blocked','shuffled'])
p.add_argument('--diagnostic',action='store_true')
p.add_argument('--full',action='store_true')
a=p.parse_args()
if platform.system()!="Linux" or platform.machine()!="x86_64": p.error("requires Linux x86_64")
if a.cpu is None: a.cpu=min(os.sched_getaffinity(0))
if a.reps<1 or a.trials<1 or a.cpu not in os.sched_getaffinity(0): p.error('check CPU, trials and reps')
if len(set(a.sources))!=len(a.sources): p.error('duplicate sources')
if a.reps>1000 or a.trials>1000000 or len(set(a.bases))!=len(a.bases): p.error('invalid matrix')
if set(a.bases)&{'blocked','shuffled'} and a.trials%4: p.error('use trials divisible by four')
if a.full and set(a.bases)&{'blocked','shuffled'}: p.error('--full requires --bases fixed rotate')
if set(a.sources)-set('load store t0 t1 t2 nta w none'.split()): p.error('unknown source')
if 'none' not in a.sources: a.sources.append('none')
if 'load' not in a.sources: a.sources.append('load')
root=Path(__file__).resolve().parent
d=a.folder.resolve()
d.mkdir(parents=True,exist_ok=False)
import shutil
for name in ['zen4_prefetch_probe.c','Makefile','run.py','analyze.py']:
    shutil.copy2(root/name,d/name)
with (d/'environment.txt').open('w') as f:
    print(platform.uname(),sys.argv,a,file=f)
    f.flush()
    for cmd in (['lscpu'],['cc','--version'],['make','-B','zen4_prefetch_probe']):
        sp.run(cmd,cwd=root,stdout=f,stderr=sp.STDOUT,check=True)
    print(Path('/proc/cpuinfo').read_text().split('\n\n')[0],file=f)
    cpu=Path('/sys/devices/system/cpu/cpu%d'%a.cpu)
    for path in ['cpufreq/scaling_governor','cpufreq/scaling_cur_freq','topology/thread_siblings_list']:
        print(path,(cpu/path).read_text() if (cpu/path).exists() else 'unknown',file=f)
import gzip,json
shutil.copy2(root/'zen4_prefetch_probe',d/'zen4_prefetch_probe')
def run(*args):
    return sp.check_output([str(d/'zen4_prefetch_probe'),'--cpu',str(a.cpu),*map(str,args)])
(d/'calibration.csv').write_bytes(run('--mode','calibrate','--trials',1000))
jobs=[]
for rep in range(a.reps):
    for src in a.sources:
        for t in (range(1,14) if a.full else [3,4,8,12]):
            for s in (range(1,9) if a.full else [1,3]):
                for q in range(1 if a.diagnostic else 16 if a.full else 10):
                    jobs.append((src,'stride',t,s,q,0,rep))
        for mode in ['region','replay']:
            for t in ([1,2,3,4,6,8,12] if a.full else [4]):
                for q in ([0,1,3,11,26,39,61] if a.diagnostic else range(64)):
                    for variant in (0,1): jobs.append((src,mode,t,1,q,variant,rep))
rng=random.Random(42)
rng.shuffle(jobs)
matrix=[]
for job in jobs:
    for policy in rng.sample(a.bases,len(a.bases)): matrix.append((*job,policy))
(d/'manifest.json').write_text(json.dumps(dict(cpu=a.cpu,trials=a.trials,jobs=matrix)))
for i,(src,m,t,s,q,v,rep,policy) in enumerate(matrix):
    if i%100==0: print(i,'/',len(matrix),flush=True)
    raw=run('--source',src,'--mode',m,'--train-step',t,'--stride-pages',s,
            '--probe',q,'--trials',a.trials,'--base',policy,'--variant',v,'--rep',rep)
    with gzip.open(d/f'sample_{i:06}.csv.gz','wb',compresslevel=1) as f: f.write(raw)
analyze(d)
