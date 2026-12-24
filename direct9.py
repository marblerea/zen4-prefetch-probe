import argparse,csv,errno,itertools,os,platform,random,statistics,subprocess as sp,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SRC=('none','load','t0','t1','t2'); PREV=('none','load','t0'); GAPS=(0,3000); REPS=12; CHUNKS=12
HEADER='rep previous source gap chunk n pmu_status dispatch l2_request demand_l2 median rate200 first5 last5'.split()
def parse(raw,rep,prev,src,gap,ref=False):
 rows=[]
 for line in raw.decode().splitlines():
  h=line.split(','); assert len(h)>=9
  a,b,g,c,n,e=h[:6]; assert (a,b,int(g),int(n))==(('reference','none',0,32768) if ref else (prev,src,gap,12 if False else 25))
  if ref: continue
  vals=list(map(int,h[9:])); assert len(vals)==25
  counts=h[6:9]; status='ok' if int(e)==0 else errno.errorcode.get(int(e),e)
  counts=[float(x)/25 for x in counts] if status=='ok' else ['']*3
  x=sorted(vals); rows.append(dict(rep=rep,previous=prev,source=src,gap=gap,chunk=int(c),n=25,pmu_status=status,dispatch=counts[0],l2_request=counts[1],demand_l2=counts[2],median=statistics.median(vals),rate200=sum(v<200 for v in vals)/25,first5=sum(v<200 for v in vals[:5])/5,last5=sum(v<200 for v in vals[-5:])/5))
 return rows
def main():
 p=argparse.ArgumentParser();p.add_argument('folder',type=Path);p.add_argument('--cpu',type=int);p.add_argument('--no-pmu',action='store_true');a=p.parse_args()
 if platform.system()!='Linux' or platform.machine()!='x86_64':p.error('Linux x86_64 required')
 cpu=min(os.sched_getaffinity(0)) if a.cpu is None else a.cpu
 if cpu not in os.sched_getaffinity(0):p.error('CPU unavailable')
 d=a.folder.resolve();d.mkdir(parents=True,exist_ok=False);raw=d/'raw';raw.mkdir();exe=d/'direct9'
 sp.run(['cc','-O2','-Wall','-Wextra','-std=gnu11','direct9.c','-o',str(exe)],cwd=ROOT,check=True)
 with (d/'environment.txt').open('w') as f:
  print(platform.uname(),cpu,a.no_pmu,hashlib.sha256(exe.read_bytes()).hexdigest(),file=f)
  for cmd in (['cc','--version'],['lscpu']):sp.run(cmd,stdout=f,check=True)
 rows=[]
 for rep in range(REPS):
  jobs=list(itertools.product(PREV,SRC,GAPS));random.Random(88+rep).shuffle(jobs)
  for prev,src,gap in jobs:
   b=sp.check_output([str(exe),str(cpu),str(SRC.index(prev)),str(SRC.index(src)),str(gap),str(int(not a.no_pmu)), '0'])
   (raw/f'{len(rows):04}_{rep}_{prev}_{src}_{gap}.csv').write_bytes(b);rows+=parse(b,rep,prev,src,gap)
 with (d/'direct9.csv').open('w',newline='') as f:csv.DictWriter(f,fieldnames=HEADER).writeheader();csv.DictWriter(f,fieldnames=HEADER).writerows(rows)
 print(d/'direct9.csv')
if __name__=='__main__':main()

