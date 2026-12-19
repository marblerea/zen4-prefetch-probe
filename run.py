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
p.add_argument('--rotate',action='store_true')
p.add_argument('--full',action='store_true')
a=p.parse_args()
if platform.system()!="Linux" or platform.machine()!="x86_64": p.error("requires Linux x86_64")
if a.cpu is None: a.cpu=min(os.sched_getaffinity(0))
if a.reps<1 or a.trials<1 or a.cpu not in os.sched_getaffinity(0): p.error('check CPU, trials and reps')
if len(set(a.sources))!=len(a.sources): p.error('duplicate sources')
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
def run(name,*args):
    sp.run([str(d/'zen4_prefetch_probe'),'--cpu',str(a.cpu),'--output',str(d/name),
            *map(str,args),*(['--rotate'] if a.rotate else [])],check=True)
shutil.copy2(root/'zen4_prefetch_probe',d/'zen4_prefetch_probe')
run('calibration.csv','--mode','calibrate','--trials',1000)
jobs=[]
for rep in range(a.reps):
    for source in a.sources:
        for t in (range(1,14) if a.full else [3,4,8,12]):
            for s in (range(1,9) if a.full else [1,3]):
                for q in range(16 if a.full else 10):
                    jobs.append((source,'stride',t,s,q))
        for mode in ['region','replay']:
            for t in ([1,2,3,4,6,8,12] if a.full else [4]):
                for q in range(64): jobs.append((source,mode,t,1,q))
(d/'expected.txt').write_text(f'{len(jobs)} {a.trials}')
random.Random(42).shuffle(jobs)
for i,(src,m,t,s,q) in enumerate(jobs):
    if i%100==0: print(i,'/',len(jobs),flush=True)
    run('sample_%06d.csv'%i,'--source',src,'--mode',m,'--train-step',t,
        '--stride-pages',s,'--probe',q,'--trials',a.trials)
analyze(d)
