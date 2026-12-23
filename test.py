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
from spatial import SETS,report
with tempfile.TemporaryDirectory() as td:
    data={}
    for src in ('load','none'):
        for q in [4,*SETS[0],*SETS[1]]:
            for v in (0,1):
                for arm in ('standard','load_trigger','anchor','no_trigger'):
                    # All arms have a location bias. Only load training adds a pattern effect.
                    value=0.1 if q==1 else 0.
                    if src=='load' and q in SETS[v] and arm!='anchor':
                        value+=0.2 if arm=='no_trigger' else 0.7
                    data['same',1,0,q,v,src,'fixed',arm]={0:('candidate',value)}
    report(Path(td),data)
    effects=read(Path(td)/'pattern_effects.csv')
    assert len(effects)==4
    for row in effects:
        assert abs(float(row['adjusted_pattern_pp'])-(50 if row['source']=='load' else 0))<1e-8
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
assert check('--arm','off')['target_line']=='17'
assert check('--arm','off','--stride-pages','3')['probe_addr']=='23'
assert check('--arm','broken')['probe_addr']=='8'
assert check('--arm','anchor','--mode','replay','--probe','3')['role']=='candidate'
assert check('--arm','direct','--train-step','1')['probe_addr']=='0'
check('--arm','broken','--train-step','2',fail=True)
check('--arm','anchor',fail=True)
check('--base','run5',fail=True)
def sequence(policy,*args):
    raw=subprocess.check_output(['./zen4_prefetch_probe','--trials','300','--base',policy,*args],text=True)
    return list(csv.DictReader(raw.splitlines()))
for policy,count in [('fixed',0),('run1',299),('run5',59),('run15',19),('blocked',3),('shuffled',219)]:
    rows=sequence(policy)
    assert rows[0]['transition']=='first'
    assert sum(r['transition']=='switch' for r in rows)==count
assert [r['base_page'] for r in sequence('rotate')]==[r['base_page'] for r in sequence('rotate','--train-step','4','--stride-pages','3','--probe','15')]
for policy in ['fixed','blocked','run1','run5','run15','rotate','shuffled']:
    rows=sequence(policy,'--train-step','12','--stride-pages','3','--probe','15')
    assert all(int(r['base_page'])+int(r['probe_addr'])<512 for r in rows)
for mode in ('same','transfer'):
    opts=['--mode',mode,'--train-step','1','--probe','6']
    assert check(*opts)['role']=='footprint'
    assert check(*opts,'--variant','1')['role']=='candidate'
    assert check(*opts,'--arm','anchor')['role']=='candidate'
    assert check(*opts,'--probe','4','--arm','no_trigger')['role']=='untriggered'
    assert check(*opts,'--probe','4','--source','none','--arm','load_trigger')['role']=='direct'
    check(*opts,'--arm','broken',fail=True)
print('native tests passed')
