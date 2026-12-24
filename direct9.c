#define main historical_main
#include "zen4_prefetch_probe.c"
#undef main
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/ioctl.h>
#include <errno.h>
#include <inttypes.h>
enum { CHUNK=25, CHUNKS=12, LINES=4096, REFS=LINES*8 };
static const char *nm[]={"none","load","t0","t1","t2"};
static operation opv[]={none,load,t0,t1,t2};
static int leader=-1,err;
static uint64_t ctr[6],ticks[CHUNK];
static void setup(int on){
 if(!on){err=ENOTSUP;return;}
 unsigned cfg[]={0x014b,0x0460,0x0143};
 for(int i=0;i<3;i++){struct perf_event_attr a={0};a.size=sizeof a;a.type=PERF_TYPE_RAW;a.config=cfg[i];a.disabled=i==0;a.exclude_kernel=1;a.exclude_hv=1;a.read_format=PERF_FORMAT_GROUP|PERF_FORMAT_TOTAL_TIME_ENABLED|PERF_FORMAT_TOTAL_TIME_RUNNING;int fd=syscall(SYS_perf_event_open,&a,0,-1,leader,0);if(fd<0){err=errno;return;}if(!i)leader=fd;}
}
static void start(void){if(!err&&(ioctl(leader,PERF_EVENT_IOC_RESET,PERF_IOC_FLAG_GROUP)<0||ioctl(leader,PERF_EVENT_IOC_ENABLE,PERF_IOC_FLAG_GROUP)<0))err=errno;}
static void stop(void){if(err)return;if(ioctl(leader,PERF_EVENT_IOC_DISABLE,PERF_IOC_FLAG_GROUP)<0){err=errno;return;}ssize_t n=read(leader,ctr,sizeof ctr);if(n!=sizeof ctr||ctr[0]!=3||!ctr[1]||ctr[2]!=ctr[1])err=EAGAIN;}
static void delay_ticks(int gap){if(gap){uint64_t s=stamp();while(stamp()-s<(unsigned)gap)_mm_pause();}}
static void run_chunk(unsigned char *p,operation op,int gap){
 for(int i=0;i<CHUNK;i++){_mm_clflush(p);_mm_mfence();op(p);_mm_mfence();delay_ticks(gap);ticks[i]=measure(p);}
}
static unsigned linkv[LINES][16] __attribute__((aligned(64)));
static unsigned walk(unsigned x,int n){for(int i=0;i<n;i++)x=*(volatile unsigned*)&linkv[x][0];return x;}
int main(int ac,char **av){
 if(ac!=7)FAIL("cpu previous source gap pmu reference");
 int cpu=number(av[1],0,CPU_SETSIZE-1),prev=number(av[2],0,4),src=number(av[3],0,4),gap=number(av[4],0,3000),pmu=number(av[5],0,1),ref=number(av[6],0,1);
 cpu_set_t set;CPU_ZERO(&set);CPU_SET(cpu,&set);if(sched_setaffinity(0,sizeof set,&set)||sysconf(_SC_PAGESIZE)!=PAGE)FAIL("cpu/page");
 if(ref){unsigned seed=57;for(unsigned i=1;i<LINES;i++){seed=1664525u*seed+1013904223u;unsigned j=(unsigned)(((uint64_t)seed*i)>>32);linkv[i][0]=linkv[j][0];linkv[j][0]=i;}unsigned x=walk(0,REFS);setup(pmu);start();x=walk(x,REFS);stop();if(x)FAIL("reference");printf("reference,none,0,%d,%d",REFS,err);if(!err)printf(",%"PRIu64",%"PRIu64",%"PRIu64,ctr[3],ctr[4],ctr[5]);putchar('\n');return 0;}
 unsigned char *p=mmap(NULL,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);if(p==MAP_FAILED)FAIL("mmap");memset(p,1,PAGE);
 setup(pmu);int pmu_error=err;run_chunk(p,opv[prev],gap);
 for(int c=0;c<CHUNKS;c++){err=pmu_error;memset(ctr,0,sizeof ctr);start();run_chunk(p,opv[src],gap);stop();printf("%s,%s,%d,%d,%d,%d",nm[prev],nm[src],gap,c,CHUNK,err);if(!err)printf(",%"PRIu64",%"PRIu64",%"PRIu64,ctr[3],ctr[4],ctr[5]);else printf(",,,");for(int i=0;i<CHUNK;i++)printf(",%"PRIu64,ticks[i]);putchar('\n');}
 return fflush(stdout)||ferror(stdout);
}

