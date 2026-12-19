import sys, tempfile, subprocess, csv
from pathlib import Path
from analyze import classify,window,analyze,read
assert classify([.48,.51,.44])=='border'
assert classify([.53,.87,.48])=='unstable'
assert window(dict(enumerate(['fast','fast','slow','slow','slow','fast'])))==('=2',[5])
assert window(dict.fromkeys(range(6),'fast'))==('>=6',[])
assert window({0:'fast',1:'border',2:'fast'})==('>=1',[2])
with tempfile.TemporaryDirectory() as temp:
    d=Path(temp)
    (d/'calibration.csv').write_text('role,latency_cycles\n'+'hot,50\ncold,275\n'*100)
    import json,gzip
    jobs=[]
    for src in ('load','none'):
        for policy in ('fixed','blocked','shuffled'):
            for i in range(3):
                with gzip.open(d/f'sample_{len(jobs):06}.csv.gz','wt',newline='') as f:
                    jobs.append([src,'stride',4,1,0,0,i,policy])
                    out=csv.writer(f)
                    out.writerow('mode train_step stride_pages trial probe latency_cycles source role cpu base_page policy variant rep'.split())
                    for j in range(100):
                        base=0 if policy=='fixed' else (j//25 if policy=='blocked' else j%4)*97
                        fast=src=='load' and policy=='shuffled'
                        out.writerow(['stride',4,1,j,0,50 if fast else 275,src,'candidate',2,base,policy,0,i])
    (d/'manifest.json').write_text(json.dumps(dict(cpu=2,trials=100,jobs=jobs)))
    analyze(d)
    row=next(r for r in read(d/'summary.csv') if r['source']=='load' and r['policy']=='shuffled')
    assert row['status']=='fast' and float(row['vs_blocked_pp'])==100
    (d/'sample_000000.csv.gz').unlink()
    try: analyze(d)
    except ValueError as e: assert 'incomplete matrix' in str(e)
    else: raise AssertionError('missing data accepted')
print('analysis tests passed')
if '--analysis-only' in sys.argv: sys.exit(0)
def check(*args,fail=False):
    r=subprocess.run(['./zen4_prefetch_probe','--trials','4',*args],text=True,capture_output=True)
    if fail:
        assert r.returncode==2,r
        return
    assert r.returncode==0,r
    rows=list(csv.DictReader(r.stdout.splitlines()))
    assert len(rows)==4 and len({x['probe'] for x in rows})==1
    return rows[0]
assert check()['probe_addr']=='8'
assert check('--train-step','4','--stride-pages','3','--probe','2')['probe_addr']=='18'
for src in 'load store t0 t1 t2 nta w none'.split():
    assert check('--source',src,'--rotate')['source']==src
assert check('--mode','region','--probe','3')['role']=='direct'
assert check('--mode','replay','--probe','3')['role']=='footprint'
assert check('--mode','region','--probe','1')['role']=='candidate'
check('--mode','region','--line-stride','2',fail=True)
check('--probe','511',fail=True)
check('--mode','region','--probe','64',fail=True)
check('--probe','oops',fail=True)
assert check('--mode','replay','--variant','1','--probe','61')['role']=='footprint'
for policy in ['blocked','shuffled']: assert check('--base',policy)['policy']==policy
check('--base','blocked','--trials','5',fail=True)
print('native tests passed')
