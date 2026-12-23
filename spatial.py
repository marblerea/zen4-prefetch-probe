"""Within-offset contrasts for V5. Rates are fractions; deltas are percentage points."""
import csv
from statistics import mean

SETS = ((1, 6, 7), (10, 2, 9))


def validate(rows, src, q, v, arm):
    trigger = 'load' if arm == 'load_trigger' else 'none' if arm == 'no_trigger' else src
    if q == 4:
        role = 'untriggered' if trigger == 'none' else 'direct'
    else:
        role = 'footprint' if arm != 'anchor' and q in SETS[v] else 'candidate'
    if any(r['role'] != role or int(r['target_line']) != q or
           int(r['probe_addr']) != q for r in rows):
        raise ValueError('unexpected spatial target or role')


def report(folder, data):
    by_line = []
    totals = []
    for (mode, t, s, q0, v0, src, policy, arm), reps in sorted(data.items()):
        if mode not in ('same', 'transfer') or q0 != 4 or v0 or arm != 'standard':
            continue
        for rep in sorted(reps):
            def rate(q, v, case, source=src):
                return data[mode,t,s,q,v,source,policy,case][rep][1]

            for case in ('standard','load_trigger'):
                trigger = src if case == 'standard' else 'load'
                prefix = [mode,src,trigger,case,rep]
                rows = []
                for v, offsets in enumerate(SETS):
                    for q in offsets:
                        hit = rate(q,v,case)
                        other = rate(q,1-v,case)
                        baseline = rate(q,0,'anchor',trigger)
                        silent = rate(q,v,'no_trigger')
                        placebo = rate(q,1-v,'no_trigger')
                        rows.append([hit,other,baseline,silent,
                                     100*(hit-other),100*(hit-baseline),
                                     100*(hit-silent),100*((hit-other)-(silent-placebo))])
                        by_line.append(prefix+[v,q]+rows[-1])
                totals.append(prefix+[rate(4,0,case),rate(4,1,case)]+
                              [mean(col) for col in zip(*rows)])
    labels = 'mode source trigger arm rep'.split()
    fields = ('trained_rate other_rate anchor_only_rate silent_rate '
              'pattern_pp over_anchor_pp over_silent_pp adjusted_pattern_pp').split()
    if not totals:
        raise ValueError('missing spatial controls')
    for name, extra, records in [('pattern_lines',['variant','q'],by_line),
                                 ('pattern_effects',['anchor_A','anchor_B'],totals)]:
        with (folder/(name+'.csv')).open('w',newline='') as f:
            writer = csv.writer(f)
            writer.writerow(labels+extra+fields)
            writer.writerows(records)
