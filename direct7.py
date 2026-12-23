"""V7 direct controls only. No Region or Stride training."""
import argparse, csv, hashlib, os, platform, random, statistics, subprocess as sp, time
from collections import defaultdict
from pathlib import Path
from compare_direct import calibration

ROOT = Path(__file__).resolve().parent
SOURCES = ('load','none','t0','t1','t2')
GAPS = (0,100,300,1000,3000)
HEADER = 'rep order source gap n hot95 cold05 cut p10 median p90 fast_rate rate200 first50 last50 controls_ok'.split()


def parse(raw):
    return list(csv.DictReader(raw.decode('ascii').splitlines()))


def summarize(rep, order, data, hot, cold):
    cut = (hot+cold)/2
    gaps = (0,) if order=='original' else GAPS
    if set(data)!={(src,g) for src in SOURCES for g in gaps}:
        raise ValueError('incomplete matrix')
    def rate(v, threshold=cut):
        return sum(x<threshold for x in v)/len(v)
    for gap in gaps:
        ok = rate(data['load',gap])>=.95 and rate(data['none',gap])<=.05
        for src in SOURCES:
            v = data[src,gap]
            if len(v)!=300 or min(v)<0:
                raise ValueError('invalid trials')
            x = sorted(v)
            yield [rep,order,src,gap,len(v),hot,cold,cut,x[30],statistics.median(v),
                   x[270],rate(v),rate(v,200),rate(v[:50]),rate(v[-50:]),int(ok)]


def collect(rows, order):
    d = defaultdict(list)
    for i,r in enumerate(rows):
        key = r['source'],int(r['gap'])
        if int(r['index'])!=i:
            raise ValueError('out of order')
        if order=='blocked' and i%300 and key!=prev:
            raise ValueError('broken block')
        if order=='mixed' and len(d[key])!=i//25:
            raise ValueError('unbalanced round')
        d[key].append(int(r['ticks']))
        prev=key
    return d


def main():
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--cpu',type=int)
    a=p.parse_args()
    if platform.system()!='Linux' or platform.machine()!='x86_64':
        p.error('requires Linux x86_64')
    allowed=os.sched_getaffinity(0)
    cpu=min(allowed) if a.cpu is None else a.cpu
    if cpu not in allowed:
        p.error('CPU unavailable')
    d=a.folder.resolve()
    d.mkdir(parents=True,exist_ok=False)
    syscpu=Path('/sys/devices/system/cpu')/f'cpu{cpu}'
    def info(path):
        return path.read_text().strip() if path.is_file() else 'unknown'
    old,new=d/'original',d/'diagnostic'
    with (d/'environment.txt').open('x') as f:
        print(platform.uname(),cpu,info(Path('/sys/class/dmi/id/bios_version')),file=f)
        for name in ['microcode/version','topology/thread_siblings_list','cpufreq/scaling_governor']:
            print(name,info(syscpu/name),file=f)
        for cmd in (['lscpu'],['cc','--version']):
            sp.run(cmd,stdout=f,check=True)
        for exe,src in [(old,'zen4_prefetch_probe.c'),(new,'direct7.c')]:
            cmd=['cc','-O2','-Wall','-Wextra','-std=gnu11',src,'-o',str(exe)]
            sp.run(cmd,cwd=ROOT,check=True)
            print(cmd,hashlib.sha256(exe.read_bytes()).hexdigest(),file=f)
            asm=sp.check_output(['objdump','-d',str(exe)])
            exe.with_suffix('.asm').write_bytes(asm)
            if not all(op in asm for op in (b'prefetcht1',b'prefetcht2')):
                raise ValueError('missing prefetch instruction')
    with (d/'direct7.csv').open('x',newline='') as f,(d/'jobs.csv').open('x',newline='') as log:
        out=csv.writer(f)
        out.writerow(HEADER)
        jobs=csv.writer(log)
        jobs.writerow(['file','start','freq_khz','sha256'])
        def sample(name,*args):
            start=time.time()
            freq=info(syscpu/'cpufreq/scaling_cur_freq')
            raw=sp.check_output(list(map(str,args)))
            (d/name).write_bytes(raw)
            jobs.writerow([name,start,freq,hashlib.sha256(raw).hexdigest()])
            return parse(raw)
        for rep in range(12):
            # Balance each protocol across early, middle and late positions.
            orders=['original','mixed','blocked']
            if rep%2: orders.reverse()
            k=(rep//2)%3
            for order in orders[k:]+orders[:k]:
                label=f'{rep}_{order}'
                hot,cold=calibration(sample(label+'_cal.csv',old,'--cpu',cpu,
                                             '--mode','calibrate','--trials',1000))
                if order=='original':
                    data={}
                    sources=list(SOURCES)
                    random.Random(rep).shuffle(sources)
                    for src in sources:
                        rows=sample(label+'_'+src+'.csv',old,'--cpu',cpu,'--source',src,
                            '--mode','stride','--train-step',1,'--stride-pages',1,'--probe',0,
                            '--trials',300,'--base','fixed','--variant',0,'--rep',rep,'--arm','direct')
                        if any(r['source']!=src or r['probe_addr']!='0' or r['arm']!='direct'
                               or int(r['cpu'])!=cpu or int(r['trial'])!=i for i,r in enumerate(rows)):
                            raise ValueError('invalid original sample')
                        data[src,0]=[int(r['latency_cycles']) for r in rows]
                else:
                    data=collect(sample(label+'.csv',new,cpu,rep+1,order),order)
                out.writerows(summarize(rep,order,data,hot,cold))
                f.flush()
    print(d/'direct7.csv')


if __name__=='__main__':
    main()
