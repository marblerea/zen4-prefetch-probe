from direct7 import SOURCES, GAPS, collect, summarize, HEADER

keys=[(s,g) for s in SOURCES for g in GAPS]
for order in ('mixed','blocked'):
    seq=keys*300 if order=='mixed' else [k for k in keys for _ in range(300)]
    rows=[dict(index=i,source=s,gap=g,ticks=275 if s=='none' or s in ('t1','t2') and g<300 else 50)
          for i,(s,g) in enumerate(seq)]
    data=collect(rows,order)
    results=[dict(zip(HEADER,r)) for r in summarize(0,order,data,50,250)]
    assert len(results)==25 and all(r['controls_ok'] for r in results)
    assert [r['fast_rate'] for r in results if r['source']=='t1']==[0,0,1,1,1]
    for bad in [rows[:-1],rows[:1]+rows[:1]+rows[2:]]:
        try:
            list(summarize(0,order,collect(bad,order),50,250))
        except ValueError:
            pass
        else:
            raise AssertionError('bad data accepted')
base={(s,0):[50]*300 for s in SOURCES}
assert all(r[-1]==0 for r in summarize(0,'original',base,50,250))
print('direct7 synthetic tests passed')
