"""V6 reanalysis of archived V5 CSVs. Inputs are read-only."""
import csv
import math
import sys
from pathlib import Path
from statistics import mean
from analyze import read
from spatial import SETS


def index(rows, fields):
    result = {}
    for r in rows:
        key = tuple(r[f] for f in fields.split())
        if key in result:
            raise ValueError(f'duplicate {key}')
        result[key] = r
    return result


def check(x, y, key):
    if not math.isclose(x, y, abs_tol=1e-7):
        raise ValueError(f'inconsistent {key}: {x} vs {y}')


def review(folder):
    summary = read(folder/'summary.csv')
    direct = {r['source']: r for r in summary if r['arm']=='direct' and r['policy']=='fixed'}
    if not {'load','none'} <= direct.keys():
        raise ValueError('missing controls')
    effects = index(read(folder/'pattern_effects.csv'), 'mode source arm rep')
    lines = index(read(folder/'pattern_lines.csv'), 'mode source arm rep variant q')
    spatial = index([r for r in summary if r['mode'] in ('same','transfer')],
                    'mode source arm variant q')
    output = []
    seen = 0
    for mode in ('same','transfer'):
        for src, d in sorted(direct.items()):
            reps = range(int(d['runs']))
            for arm in ('standard','load_trigger'):
                trigger = src if arm=='standard' else 'load'
                controls, raw, adjusted, net = [], [], [], []
                for i in reps:
                    key = (mode,src,arm,str(i))
                    e = effects[key]
                    if e['trigger'] != trigger:
                        raise ValueError(f'wrong trigger {key}')
                    controls.extend(float(e[f'anchor_{v}']) for v in 'AB')
                    group = [lines[key+(str(v),str(q))]
                             for v,qs in enumerate(SETS) for q in qs]
                    for field in ('pattern_pp','adjusted_pattern_pp','over_anchor_pp','over_silent_pp'):
                        check(mean(float(r[field]) for r in group), float(e[field]), key)
                    raw.append(float(e['pattern_pp']))
                    adjusted.append(float(e['adjusted_pattern_pp']))
                    if arm=='load_trigger':
                        null = effects[mode,'none',arm,str(i)]
                        net.append(adjusted[-1]-float(null['adjusted_pattern_pp']))
                    seen += 1
                def rate(source, case, v, q):
                    return float(spatial[mode,source,case,str(v),str(q)]['fast_rate'])
                for v,qs in enumerate(SETS):
                    check(mean(controls[v::2]), rate(src,arm,v,4), (mode,src,arm,v))
                    for q in qs:
                        for i in reps:
                            r = lines[mode,src,arm,str(i),str(v),str(q)]
                            a,b,c,h = [float(r[k]) for k in
                                       ('trained_rate','other_rate','silent_rate','anchor_only_rate')]
                            check(100*(a-b),float(r['pattern_pp']),r)
                            check(100*(a-h),float(r['over_anchor_pp']),r)
                            check(100*(a-c),float(r['over_silent_pp']),r)
                            opposite = lines[mode,src,'standard',str(i),str(v),str(q)]
                            check(c,float(opposite['silent_rate']),r)
                        def avg(field):
                            return mean(float(lines[mode,src,arm,str(i),str(v),str(q)][field]) for i in reps)
                        check(avg('trained_rate'),rate(src,arm,v,q),q)
                        check(avg('other_rate'),rate(src,arm,1-v,q),q)
                        check(avg('anchor_only_rate'),rate(trigger,'anchor',0,q),q)
                        silent = rate(src,'no_trigger',v,q)
                        check(avg('silent_rate'),silent,q)
                        check(avg('adjusted_pattern_pp'),avg('pattern_pp')-
                              100*(silent-rate(src,'no_trigger',1-v,q)),q)
                output.append([mode,src,arm,trigger,float(d['fast_rate']),min(controls),
                               max(controls),mean(raw),mean(adjusted),
                               *([mean(net),min(net),max(net),sum(x>1e-7 for x in net)]
                                 if net else ['']*4),len(reps)])
    if len(effects)!=seen or len(lines)!=6*seen:
        raise ValueError('unexpected rows')
    return output


def emit(stream, folders):
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(('folder mode source arm trigger source_direct_rate trigger_min trigger_max '
                     'pattern_pp adjusted_pp net_pp net_min_pp net_max_pp positive_reps reps').split())
    for arg in folders:
        for row in review(Path(arg)):
            writer.writerow([Path(arg).name]+[round(x,5) if isinstance(x,float) else x for x in row])


def write_review(folder):
    with (folder/'training_review.csv').open('w',newline='') as f:
        emit(f,[folder])


if __name__ == '__main__':
    emit(sys.stdout, sys.argv[1:] or ['v5_check','v5_sources','v5_full'])
