"""Rebuild two historical revisions and compare direct controls only."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import platform
import statistics
import subprocess as sp
import time

REVS = {'v4':'294414211b572d17ad382e349ef3956fa2b1f637',
        'v5':'ab66e66da5ff2ab39f773b35d860d10e261c5ff7'}
ROOT = Path(__file__).resolve().parent


def calibration(rows):
    hot, cold = [sorted(int(r['latency_cycles']) for r in rows if r['role']==role)
                 for role in ('hot','cold')]
    if len(hot)!=500 or len(cold)!=500 or hot[475]>=cold[25]:
        raise ValueError('invalid calibration')
    return hot[475], cold[25]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--cpu',type=int)
    p.add_argument('--bios',default='unknown')
    a = p.parse_args()
    if platform.system()!='Linux' or platform.machine()!='x86_64':
        p.error('Linux x86_64 required')
    allowed = os.sched_getaffinity(0)
    cpu = min(allowed) if a.cpu is None else a.cpu
    if cpu not in allowed:
        p.error('CPU unavailable')
    sources = {v:sp.check_output(['git','show',rev+':zen4_prefetch_probe.c'],cwd=ROOT)
               for v,rev in REVS.items()}
    d = a.folder.resolve()
    d.mkdir(parents=True,exist_ok=False)
    syscpu = Path(f'/sys/devices/system/cpu/cpu{cpu}')
    def info(path):
        return path.read_text().strip() if path.is_file() else 'unknown'
    with (d/'environment.txt').open('x') as f:
        print(platform.uname(),cpu,'bios',a.bios,info(Path('/sys/class/dmi/id/bios_version')),file=f)
        for item in ['microcode/version','cpufreq/scaling_governor','topology/thread_siblings_list']:
            print(item,info(syscpu/item),file=f)
        for cmd in (['lscpu'],['cc','--version']):
            sp.run(cmd,stdout=f,check=True)
        for v,source in sources.items():
            (d/(v+'.c')).write_bytes(source)
            cmd = ['cc','-O2','-Wall','-Wextra','-std=gnu11',v+'.c','-o',v]
            sp.run(cmd,cwd=d,check=True)
            print(REVS[v],cmd,hashlib.sha256((d/v).read_bytes()).hexdigest(),file=f)
            asm = sp.check_output(['objdump','-d',str(d/v)])
            (d/(v+'.asm')).write_bytes(asm)
            if not all(op in asm for op in (b'prefetcht1',b'prefetcht2')):
                raise ValueError('missing instruction in '+v)

    def sample(v,label,*args):
        raw = sp.check_output([str(d/v),'--cpu',str(cpu),*args])
        (d/(label+'.csv')).write_bytes(raw)
        return list(csv.DictReader(raw.decode().splitlines()))

    with (d/'direct.csv').open('x',newline='') as f:
        out = csv.writer(f)
        out.writerow('rep version source hot95 cold05 cut median fast_rate rate200 time freq_khz'.split())
        for rep in range(6):
            order = ('v4','v5') if rep%2==0 else ('v5','v4')
            cuts = {v:calibration(sample(v,f'{rep}_{v}_cal','--mode','calibrate','--trials','1000'))
                    for v in order}
            for src in ('load','none','t0','t1','t2'):
                for v in order:
                    stamp = time.time()
                    freq = info(syscpu/'cpufreq/scaling_cur_freq')
                    rows = sample(v,f'{rep}_{v}_{src}','--mode','stride','--arm','direct',
                                  '--train-step','1','--probe','0','--base','fixed',
                                  '--source',src,'--trials','300','--rep',str(rep))
                    if len(rows)!=300 or any(r['source']!=src or r['arm']!='direct' or
                            r['probe_addr']!='0' or int(r['cpu'])!=cpu or int(r['trial'])!=i
                            for i,r in enumerate(rows)):
                        raise ValueError('invalid direct sample')
                    ticks = [int(r['latency_cycles']) for r in rows]
                    cut = statistics.mean(cuts[v])
                    out.writerow([rep,v,src,*cuts[v],cut,statistics.median(ticks),
                                  statistics.mean(t<cut for t in ticks),
                                  statistics.mean(t<200 for t in ticks),stamp,freq])
    print(d/'direct.csv')


if __name__=='__main__':
    main()
