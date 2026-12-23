from direct8 import *
import tempfile, sys
from unittest.mock import patch

def fake(cmd,**kwargs):
    if cmd[0]=='objdump':
        return b''
    cpu,a,b,g,pmu,ref=map(int,cmd[1:])
    n=32768 if ref else 300
    src=SRC[b]
    counts=f'0,{n if src.startswith("t") else 0},0,{n if ref or src=="t1" else 0}' if pmu else '13,,,'
    return (f'{SRC[a]},{src},{g},{n},{counts}\n'+
            ('' if ref else ('50\n' if src in ('load','t0') else '275\n')*n)).encode()

def build(cmd,**kwargs):
    if '-o' in cmd:
        Path(cmd[-1]).write_bytes(b'mock')

for disabled in (False,True):
    with tempfile.TemporaryDirectory() as td, patch.object(platform,'system',return_value='Linux'),          patch.object(platform,'machine',return_value='x86_64'),          patch.object(os,'sched_getaffinity',return_value={2},create=True),          patch.object(sp,'run',side_effect=build),patch.object(sp,'check_output',side_effect=fake):
        d=Path(td)/'test'
        with patch.object(sys,'argv',['direct8.py',str(d)]+(['--no-pmu'] if disabled else [])):
            main()
        with (d/'comparison.csv').open() as f:
            results=list(csv.DictReader(f))
        assert len(results)==30
        assert all(int(r['valid_reps'])==12 for r in results)
        for r in results:
            assert int(r['pmu_pairs'])==(0 if disabled else 12)
            assert r['delta_demand_l2']==('' if disabled else str(float(r['source']=='t1')))
        rows=[]
        for file in sorted((d/'raw').glob('*.txt')):
            _,rep,a,b,g,ref=file.stem.split('_')
            rows.append(decode(file.read_bytes(),int(rep),a,b,int(g),bool(int(ref))))
        assert len(rows)==372
        for r in rows:
            if r['source']=='none': r['rate200']=.4
        assert all(r[3]==0 and r[7]==0 for r in summarize(rows))
        try: list(summarize(rows[:-1]))
        except ValueError: pass
        else: raise AssertionError('missing job')
try: decode(b'none,t1,0,300,0,300,0,0\n50\n',0,'none','t1',0)
except ValueError: pass
else: raise AssertionError('missing samples')
print('V8 synthetic tests passed')
