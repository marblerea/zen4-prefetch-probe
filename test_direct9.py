import subprocess
from direct9 import parse
h="none,t1,0,0,25,0,0,2,0,"+(",".join(["50"]*25))+"\n"
r=parse(h.encode(),0,"none","t1",0)
assert len(r)==1 and r[0]["rate200"]==1 and r[0]["first5"]==1 and r[0]["last5"]==1
print("V9 parser test passed")
