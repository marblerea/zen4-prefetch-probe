// Separate direct-control experiment. Reuse V5 operations and timestamps unchanged.
#define main historical_main
#include "zen4_prefetch_probe.c"
#undef main

typedef struct { int src, gap; } condition;
enum { SOURCES=5, GAPS=5, COUNT=SOURCES*GAPS, TRIALS=300 };
static const char *labels[SOURCES]={"load","none","t0","t1","t2"};
static operation const ops7[SOURCES]={load,none,t0,t1,t2};
static const int delays[GAPS]={0,100,300,1000,3000};
static uint64_t times7[COUNT*TRIALS];
static condition plan[COUNT*TRIALS];

int main(int argc,char **argv){
    if(argc!=4) FAIL("expected cpu seed mixed|blocked");
    int cpu=number(argv[1],0,CPU_SETSIZE-1);
    unsigned seed=number(argv[2],1,100000);
    int blocked=!strcmp(argv[3],"blocked");
    if(!blocked && strcmp(argv[3],"mixed")) FAIL("invalid order");
    cpu_set_t set;
    CPU_ZERO(&set); CPU_SET(cpu,&set);
    if(sched_setaffinity(0,sizeof set,&set)) FAIL("affinity");
    if(sysconf(_SC_PAGESIZE)!=PAGE) FAIL("requires 4KiB pages");
    unsigned char *p=mmap(NULL,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(p==MAP_FAILED) FAIL("mmap");
    memset(p,1,PAGE);
    memset(times7,0,sizeof times7);
    for(int i=0;i<(blocked?1:TRIALS);i++){
        condition list[COUNT];
        for(int j=0;j<COUNT;j++){
            seed=1664525u*seed+1013904223u;
            int k=(int)(((uint64_t)seed*(j+1))>>32);
            if(k!=j) list[j]=list[k];
            list[k]=(condition){j%SOURCES,j/SOURCES};
        }
        for(int j=0;j<COUNT;j++){
            if(blocked) for(int k=0;k<TRIALS;k++) plan[j*TRIALS+k]=list[j];
            else plan[i*COUNT+j]=list[j];
        }
    }
    for(int i=0;i<COUNT*TRIALS;i++){
        operation op=ops7[plan[i].src];
        int gap=delays[plan[i].gap];
        _mm_clflush(p);
        _mm_mfence();
        op(p);
        _mm_mfence();
        if(gap){
            uint64_t start=stamp();
            while(stamp()-start<(uint64_t)gap) _mm_pause();
        }
        times7[i]=measure(p);
    }
    puts("index,source,gap,ticks");
    for(int i=0;i<COUNT*TRIALS;i++)
        printf("%d,%s,%d,%llu\n",i,labels[plan[i].src],delays[plan[i].gap],
               (unsigned long long)times7[i]);
    munmap(p,PAGE);
    return fflush(stdout)||ferror(stdout);
}
