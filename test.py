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
    for i in range(3):
        with (d/f'sample_{i}.csv').open('w',newline='') as f:
            out=csv.writer(f)
            out.writerow('mode train_step stride_pages line_stride region_lines trial probe probe_addr latency_cycles source role cpu base_page rotate'.split())
            for j in range(100):
                out.writerow(['stride',4,1,0,0,j,0,4,50 if j<95 else 275,'load','candidate',2,0,0])
    analyze(d)
    assert read(d/'summary.csv')[0]['status']=='fast'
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
print('native tests passed')
