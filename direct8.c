// Only the current process in user mode. See Linux perf amdzen4/cache.json.
#define main historical_main
#include "zen4_prefetch_probe.c"
#undef main
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/ioctl.h>
#include <errno.h>
#include <inttypes.h>

enum { NTEST=300, LINES=4096, REFS=LINES*8 };
static const char *names8[]={"none","load","t0","t1","t2"};
static operation ops8[]={none,load,t0,t1,t2};
static uint64_t ticks[NTEST];
static int leader=-1,err;
static void setup_counts(int enable){
    if(!enable){err=ENOTSUP;return;}
    const unsigned configs[]={0x014b,0x0460,0x0143};
    for(int i=0;i<3;i++){
        struct perf_event_attr a={0};
        a.size=sizeof a;
        a.type=PERF_TYPE_RAW;
        a.config=configs[i];
        a.disabled=i==0;
        a.exclude_kernel=1;
        a.exclude_hv=1;
        a.read_format=PERF_FORMAT_GROUP|PERF_FORMAT_TOTAL_TIME_ENABLED|PERF_FORMAT_TOTAL_TIME_RUNNING;
        int fd=syscall(SYS_perf_event_open,&a,0,-1,leader,0);
        if(fd<0){err=errno;return;}
        if(!i) leader=fd;
    }
}
static void begin_counts(void){
    if(err)return;
    if(ioctl(leader,PERF_EVENT_IOC_ENABLE,PERF_IOC_FLAG_GROUP)<0)err=errno;
}
static uint64_t counts[6];
static void end_counts(void){
    if(err)return;
    if(ioctl(leader,PERF_EVENT_IOC_DISABLE,PERF_IOC_FLAG_GROUP)<0){err=errno;return;}
    ssize_t n=read(leader,counts,sizeof counts);
    if(n<0)err=errno;
    else if(n!=sizeof counts || counts[0]!=3 || !counts[1] || counts[2]!=counts[1])err=EAGAIN;
}
static __attribute__((noinline)) void block(unsigned char *p,operation op,int gap){
    for(int i=0;i<NTEST;i++){
        _mm_clflush(p);
        _mm_mfence();
        op(p);
        _mm_mfence();
        if(gap){
            uint64_t start=stamp();
            while(stamp()-start<(unsigned)gap)_mm_pause();
        }
        ticks[i]=measure(p);
    }
}
static unsigned next_line[LINES][16] __attribute__((aligned(64)));
static unsigned walk(unsigned pos,int steps){
    for(int i=0;i<steps;i++)pos=*(volatile unsigned *)&next_line[pos][0];
    return pos;
}
int main(int argc,char **argv){
    if(argc!=7)FAIL("cpu previous current gap pmu reference");
    int cpu=number(argv[1],0,CPU_SETSIZE-1),prev=number(argv[2],0,4);
    int cur=number(argv[3],0,4),gap=number(argv[4],0,3000);
    int enable=number(argv[5],0,1),ref=number(argv[6],0,1);
    cpu_set_t set;
    CPU_ZERO(&set);CPU_SET(cpu,&set);
    if(sched_setaffinity(0,sizeof set,&set)||sysconf(_SC_PAGESIZE)!=PAGE)FAIL("cpu/page");
    setup_counts(enable);
    if(ref){
        // Warm a randomized 256 KiB pointer cycle, larger than L1D.
        unsigned seed=57;
        for(unsigned i=1;i<LINES;i++){
            seed=1664525u*seed+1013904223u;
            unsigned j=(unsigned)(((uint64_t)seed*i)>>32);
            next_line[i][0]=next_line[j][0];
            next_line[j][0]=i;
        }
        unsigned pos=walk(0,REFS);
        begin_counts();
        pos=walk(pos,REFS);
        end_counts();
        if(pos)FAIL("reference cycle");
    }else{
        unsigned char *p=mmap(NULL,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
        if(p==MAP_FAILED)FAIL("mmap");
        memset(p,1,PAGE);
        block(p,ops8[prev],gap);
        begin_counts();
        block(p,ops8[cur],gap);
        end_counts();
    }
    printf("%s,%s,%d,%d,%d",names8[prev],names8[cur],gap,ref?REFS:NTEST,err);
    if(!err)for(int i=3;i<6;i++)printf(",%" PRIu64,counts[i]);
    else printf(",,,");
    putchar('\n');
    if(!ref)for(int i=0;i<NTEST;i++)printf("%" PRIu64 "\n",ticks[i]);
    return fflush(stdout)||ferror(stdout);
}
