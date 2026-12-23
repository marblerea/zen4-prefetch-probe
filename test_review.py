"""Archive checks and simulated direct-control orchestration, no hardware required."""
import csv
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

import compare_direct as ab
from analyze import read
from review import review, write_review

for name, count in [('v5_check',8),('v5_sources',32),('v5_full',32)]:
    rows = review(Path(name))
    assert len(rows)==count
    assert all(r[9]==0 for r in rows if r[1]=='none' and r[2]=='load_trigger')
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    for file in ['summary.csv','pattern_lines.csv','pattern_effects.csv']:
        shutil.copy(Path('v5_full')/file,d)
    write_review(d)
    rows = read(d/'training_review.csv')
    load = next(r for r in rows if r['mode']=='transfer' and r['source']=='load'
                and r['arm']=='load_trigger')
    assert load['positive_reps']=='2' and abs(float(load['net_pp'])-7.11111)<1e-5
    with (d/'pattern_lines.csv').open('a') as f:
        f.write((d/'pattern_lines.csv').read_text().splitlines()[1]+'\n')
    try:
        review(d)
    except ValueError as e:
        assert 'duplicate' in str(e)
    else:
        raise AssertionError('duplicate accepted')

    def build(cmd,**kw):
        if cmd[0]=='cc' and '-o' in cmd:
            (kw['cwd']/cmd[-1]).write_bytes(b'mock')

    original = subprocess.run
    real = subprocess.check_output
    def output(cmd,**kw):
        if cmd[0]=='git':
            return real(cmd,**kw)
        if cmd[0]=='objdump':
            return b'prefetcht1 prefetcht2'
        options = dict(zip(cmd[1::2],cmd[2::2]))
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow('trial role latency_cycles source arm probe_addr cpu'.split())
        for i in range(int(options['--trials'])):
            src = options.get('--source')
            hot = i%2 if not src else src!='none'
            writer.writerow([i,'hot' if hot else 'cold',50 if hot else 275,src,'direct',0,2])
        return buf.getvalue().encode()

    with patch.object(sys,'argv',['compare_direct.py',str(d/'ab')]), \
         patch.object(ab.platform,'system',return_value='Linux'), \
         patch.object(ab.platform,'machine',return_value='x86_64'), \
         patch.object(ab.os,'sched_getaffinity',return_value={2},create=True), \
         patch.object(ab.sp,'run',side_effect=lambda cmd,**kw: original(cmd,**kw) if cmd[0]=='git' else build(cmd,**kw)), \
         patch.object(ab.sp,'check_output',side_effect=output):
        ab.main()
    direct = read(d/'ab'/'direct.csv')
    assert len(direct)==60 and all(float(r['fast_rate'])==(r['source']!='none') for r in direct)
    assert [r['version'] for r in direct if r['source']=='load']==['v4','v5','v5','v4']*3
print('archive and simulated A/B tests passed')
