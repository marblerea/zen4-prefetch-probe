import argparse,subprocess as sp,os,platform,random,sys
import gzip,json,hashlib,time,shutil
from pathlib import Path
from analyze import analyze

p=argparse.ArgumentParser()
p.add_argument('folder',type=Path)
p.add_argument('--cpu',type=int,default=None)
p.add_argument('--trials',type=int,default=300)
p.add_argument('--reps',type=int,default=3)
p.add_argument('--sources',nargs='+',default=['load','none'])
p.add_argument('--bios',default='unknown')
p.add_argument('--bases',nargs='+',default=['fixed'],choices=['fixed','rotate','blocked','shuffled','run1','run5','run15'])
p.add_argument('--diagnostic',action='store_true')
p.add_argument('--full',action='store_true')
p.add_argument('--resume',action='store_true')
p.add_argument('--profile',choices=['spatial','stride','legacy'],default='spatial')
a=p.parse_args()
if a.profile=='spatial' and (a.bases!=['fixed'] or a.full):
    p.error('spatial uses fixed only; omit --full for the 64-line scan')
if a.full and a.diagnostic: p.error('choose one profile')
for k in (1,5,15):
    if f'run{k}' in a.bases and a.trials%(4*k): p.error(f'run{k} requires trials divisible by {4*k}')
if platform.system()!="Linux" or platform.machine()!="x86_64": p.error("requires Linux x86_64")
if a.cpu is None: a.cpu=min(os.sched_getaffinity(0))
if a.reps<1 or a.trials<1 or a.cpu not in os.sched_getaffinity(0): p.error('check CPU, trials and reps')
if len(set(a.sources))!=len(a.sources): p.error('duplicate sources')
if a.reps>1000 or a.trials>1000000 or len(set(a.bases))!=len(a.bases): p.error('invalid matrix')
if set(a.bases)&{'blocked','shuffled'} and a.trials%4: p.error('use trials divisible by four')
if a.full and a.bases!=['fixed']: p.error('--full requires --bases fixed (max span)')
if set(a.sources)-set('load store t0 t1 t2 nta w none'.split()): p.error('unknown source')
if 'none' not in a.sources: a.sources.append('none')
if 'load' not in a.sources: a.sources.append('load')
root=Path(__file__).resolve().parent
d=a.folder.resolve()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

rng=random.Random(42)
jobs=[]
for rep in range(a.reps):
    for src in a.sources:
        jobs.append((src,'stride',1,1,0,0,rep,'direct'))
        if a.profile=='spatial':
            for mode in ('same','transfer'):
                for q in ([0,1,2,4,5,6,7,9,10,15] if a.diagnostic else range(64)):
                    jobs.append((src,mode,1,1,q,0,rep,'anchor'))
                    for v in (0,1):
                        for arm in ('standard','load_trigger','no_trigger'):
                            jobs.append((src,mode,1,1,q,v,rep,arm))
            continue
        for t in (range(1,14) if a.full else [3,4,8,12]):
            for s in (range(1,9) if a.full else [1,3]):
                for q in range(1 if a.diagnostic else 16):
                    for arm in (['standard','off','broken'] if t>=3 else ['standard','off']):
                        jobs.append((src,'stride',t,s,q,0,rep,arm))
        if a.profile=='stride': continue
        for m in ['region','replay']:
            for t in ([1,2,3,4,6,8,12] if a.full else [4]):
                for q in ([0,1,3,11,26,35,39,41,47,53,59,61] if a.diagnostic else range(64)):
                    for v in (0,1):
                        jobs.append((src,m,t,1,q,v,rep,'standard'))
                    if m=='replay': jobs.append((src,m,t,1,q,0,rep,'anchor'))
rng.shuffle(jobs)
matrix=[]
for *job,arm in jobs:
    for policy in rng.sample(a.bases,len(a.bases)):
        matrix.append([*job,policy,arm])
files=['review.py','spatial.py','zen4_prefetch_probe.c','Makefile','run.py','analyze.py','test.py']
meta=dict(version=6,cpu=a.cpu,trials=a.trials,jobs=matrix,bios=a.bios,
          hashes={f:digest(root/f) for f in files},host=platform.node())
exe=d/'zen4_prefetch_probe'
if not a.resume:
    d.mkdir(parents=True,exist_ok=False)
    for name in files: shutil.copy2(root/name,d/name)
    with (d/'environment.txt').open('w') as f:
        print(platform.uname(),sys.argv,a,file=f)
        f.flush()
        for cmd in (['lscpu'],['cc','--version'],['make','-B','zen4_prefetch_probe']):
            sp.run(cmd,cwd=root,stdout=f,stderr=sp.STDOUT,check=True)
        print(Path('/proc/cpuinfo').read_text().split('\n\n')[0],file=f)
        cpu=Path('/sys/devices/system/cpu/cpu%d'%a.cpu)
        for path in ['cpufreq/scaling_governor','cpufreq/scaling_cur_freq','topology/thread_siblings_list']:
            print(path,(cpu/path).read_text() if (cpu/path).exists() else 'unknown',file=f)
    shutil.copy2(root/exe.name,exe)
    if shutil.which('objdump'):
        (d/'assembly.txt').write_bytes(sp.check_output(['objdump','-d',str(exe)]))
    meta['binary']=digest(exe)
    (d/'manifest.json').write_text(json.dumps(meta))
else:
    meta['binary']=digest(exe)
    if meta!=json.loads((d/'manifest.json').read_text()): p.error('resume configuration, host or build mismatch')

def run(*args):
    return sp.check_output([str(exe),'--cpu',str(a.cpu),*map(str,args)])

log=d/'checksums.tsv'
known={}
if log.exists():
    # A crash can leave only the final append incomplete.
    raw_log=log.read_bytes()
    if raw_log and not raw_log.endswith(b'\n'):
        log.write_bytes(raw_log[:raw_log.rfind(b'\n')+1])
    for line in log.read_text().splitlines():
        name,sha,stamp=line.split()
        known[name]=sha

def done(path):
    return path.exists() and known.get(path.name)==digest(path)

def save(path,content):
    tmp=path.with_suffix('.partial')
    tmp.write_bytes(content)
    tmp.replace(path)
    known[path.name]=digest(path)
    with log.open('a') as f: print(path.name,known[path.name],time.time(),file=f)

for i,(src,m,t,s,q,v,rep,policy,arm) in enumerate(matrix):
    path=d/f'sample_{i:06}.csv.gz'
    if i%500==0:
        cal=d/('calibration.csv' if not i else f'cal_{i}.csv')
        if not done(cal):
            save(cal,run('--mode','calibrate','--trials',1000))
    if a.resume and done(path): continue
    if i%100==0: print(i,'/',len(matrix),flush=True)
    raw=run('--source',src,'--mode',m,'--train-step',t,'--stride-pages',s,
            '--probe',q,'--trials',a.trials,'--base',policy,'--variant',v,'--rep',rep,'--arm',arm)
    save(path,gzip.compress(raw,compresslevel=1))
analyze(d)
