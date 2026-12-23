#define _GNU_SOURCE
#include <x86intrin.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define PAGE 4096
#define N 512
#define LINE 64
#define FAIL(msg) do { fprintf(stderr,"%s\n",msg); exit(2); } while(0)

static int number(const char *s,int min,int max){
    char *end;
    long n=strtol(s,&end,10);
    if(end==s || *end || n<min || n>max) FAIL("invalid numeric argument");
    return (int)n;
}
typedef void (*operation)(unsigned char *);
#define OP(name,ins) static __attribute__((noinline)) void name(unsigned char *p){ \
    __asm__ volatile(ins :: "r"(p) : "eax","memory"); }
OP(load,"movzbl (%0), %%eax")
OP(store,"movb $1, (%0)")
OP(t0,"prefetcht0 (%0)")
OP(t1,"prefetcht1 (%0)")
OP(t2,"prefetcht2 (%0)")
OP(nta,"prefetchnta (%0)")
OP(w,"prefetchw (%0)")
OP(none,"")
static inline uint64_t stamp(void){
    unsigned aux;
    _mm_lfence();
    uint64_t t=__rdtscp(&aux);
    _mm_lfence();
    return t;
}
static __attribute__((noinline)) uint64_t measure(unsigned char *p){
    uint64_t t=stamp();
    (void)*(volatile unsigned char *)p;
    return stamp()-t;
}
int main(int argc,char **argv){
    const char *mode="stride", *src="load", *file=NULL;
    const char *policy="fixed";
    int variant=0,rep=0;
    const char *arm="standard";
    int T=8,s=1,l=1,R=64,q=-1,n=300,cpu=-1,rotate=0;
    for(int i=1;i<argc;i++){
        const char *key=argv[i];
        if(!strcmp(key,"--rotate")){policy="rotate"; continue;}
        if(++i==argc) FAIL("missing option value");
        char *v=argv[i];
        if(!strcmp(key,"--arm")) arm=v;
        else if(!strcmp(key,"--base")) policy=v;
        else if(!strcmp(key,"--variant")) variant=number(v,0,1);
        else if(!strcmp(key,"--rep")) rep=number(v,0,999);
        else if(!strcmp(key,"--mode")) mode=v;
        else if(!strcmp(key,"--source")) src=v;
        else if(!strcmp(key,"--train-step")) T=number(v,1,128);
        else if(!strcmp(key,"--stride-pages")) s=number(v,1,511);
        else if(!strcmp(key,"--line-stride")) l=number(v,1,63);
        else if(!strcmp(key,"--region-lines")) R=number(v,16,64);
        else if(!strcmp(key,"--probe")) q=number(v,0,511);
        else if(!strcmp(key,"--trials")) n=number(v,1,1000000);
        else if(!strcmp(key,"--cpu")) cpu=number(v,0,CPU_SETSIZE-1);
        else if(!strcmp(key,"--output")) file=v;
        else FAIL("unknown option");
    }
    int stride=!strcmp(mode,"stride"), replay=!strcmp(mode,"replay");
    int cal=!strcmp(mode,"calibrate");
    int same=!strcmp(mode,"same"), spatial=same||!strcmp(mode,"transfer");
    if(spatial && (l!=1 || R!=64 || s!=1 || T!=1 || strcmp(policy,"fixed")))
        FAIL("same/transfer use one pattern and a fixed 64-line page");
    if(!spatial && !stride && !replay && !cal && strcmp(mode,"region")) FAIL("invalid mode");
    if(q<0) q=stride||cal?0:1;
    if((stride && (T+q)*s>=N)||(!stride && q>=R)) FAIL("probe outside mapping");
    if((stride||cal) && (l!=1||R!=64)) FAIL("region options require region or replay");
    if(!stride && s!=1) FAIL("stride-pages requires stride");
    if(cal && (q || strcmp(src,"load"))) FAIL("calibration uses load, probe 0");
    const char *names[]={"load","store","t0","t1","t2","nta","w","none"};
    operation ops[]={load,store,t0,t1,t2,nta,w,none},op=NULL;
    for(int j=0;j<8;j++) if(!strcmp(src,names[j])) op=ops[j];
    if(!op) FAIL("invalid source");
    int pattern[]={0,3,7,8,12,15,19,20,27,31,36,40,45,51,57,63};
    if(variant && (stride||cal||R!=64||l!=1)) FAIL("variant requires default page layout");
    if(variant) for(int j=1;j<16;j++) pattern[j]=64-pattern[j];
    // Two disjoint sets of offsets, same anchor and equal access counts.
    const int tile[2][4]={{4,1,6,7},{4,10,2,9}};
    if(spatial) memcpy(pattern,tile[variant],sizeof tile[0]);
    int blocked=!strcmp(policy,"blocked"), shuffled=!strcmp(policy,"shuffled");
    int burst=!strcmp(policy,"run1")?1:!strcmp(policy,"run5")?5:!strcmp(policy,"run15")?15:0;
    int broken=!strcmp(arm,"broken"), off=!strcmp(arm,"off"), anchor=!strcmp(arm,"anchor");
    int direct=!strcmp(arm,"direct");
    int common=!strcmp(arm,"load_trigger"), silent=!strcmp(arm,"no_trigger");
    if(spatial && !(!strcmp(arm,"standard") || common || silent || anchor))
        FAIL("bad spatial arm");
    if(!spatial && strcmp(arm,"standard") && !(stride && (broken||off||direct)) && !(replay && anchor))
        FAIL("invalid arm");
    if(broken && T<3) FAIL("broken requires T>=3");
    if(direct && (q||T!=1)) FAIL("direct requires T1 q0");
    if(burst && n%(4*burst)) FAIL("unbalanced run length");
    rotate=strcmp(policy,"fixed")!=0;
    if(rotate && !burst && !blocked && !shuffled && strcmp(policy,"rotate")) FAIL("invalid base policy");
    int span=stride?(T+q)*s+1:replay?T+1:1;
    if(rotate && span>96) FAIL("base range exceeded");
    if((blocked||shuffled) && n%4) FAIL("matched pools require span<=96 and trials divisible by 4");
    int used[64]={0};
    if(!stride && !cal) for(int j=0;j<(spatial?4:16);j++){
        pattern[j]=pattern[j]*l%R;
        if(used[pattern[j]]++) FAIL("duplicate region offsets");
    }
    if(cpu<0) cpu=sched_getcpu();
    if(cpu<0 || cpu>=CPU_SETSIZE || sysconf(_SC_PAGESIZE)!=PAGE) FAIL("unsupported CPU or page size");
    cpu_set_t set;
    CPU_ZERO(&set); CPU_SET(cpu,&set);
    if(sched_setaffinity(0,sizeof set,&set)){perror("affinity");return 1;}
    size_t bytes=N*PAGE;
    unsigned char *mem=mmap(NULL,bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(mem==MAP_FAILED){perror("mmap");return 1;}
    if(madvise(mem,bytes,MADV_NOHUGEPAGE)) {perror("nohugepage");return 1;}
    memset(mem,1,bytes);
    FILE *out=file?fopen(file,"wx"):stdout;
    if(!out){perror(file);return 1;}
    fprintf(out,"mode,train_step,stride_pages,line_stride,region_lines,trial,probe,probe_addr,latency_cycles,source,role,cpu,base_page,rotate,policy,variant,rep,arm,prev_page,transition,run_pos,target_line\n");
    int order[128];
    unsigned seed=42;
    for(int j=0;j<T;j++){
        seed=1664525u*seed+1013904223u;
        int k=(int)(seed%(unsigned)(j+1));
        if(k!=j) order[j]=order[k];
        order[k]=j+1;
    }
    int addr=stride?(T+q)*s:q;
    // Hold the training sequence constant for off-grid tests.
    if(off && s>1) addr--;
    if(direct) addr=0;
    int offset=off && s==1 ? 17 : 0;
    // Matched schedules visit exactly the same four relative bases.
    int *bases=calloc((size_t)n,sizeof *bases);
    if(!bases) FAIL("allocation failed");
    for(int i=0;i<n;i++){
        if(burst) bases[i]=((i/burst+rep)%4)*97;
        else if(blocked||shuffled) bases[i]=((i/(n/4)+rep)%4)*97;
        else if(rotate) bases[i]=(int)(((uint64_t)i*2654435761u % 4294967296ULL) % (N-96+1));
    }
    seed=12345u+rep;
    if(shuffled) for(int i=n-1;i>0;i--){
        seed=1664525u*seed+1013904223u;
        int j=(int)((uint64_t)seed*(i+1)>>32);
        int t=bases[i];bases[i]=bases[j];bases[j]=t;
    }
    int pos=0;
    for(int i=0;i<n;i++){
        int base=bases[i],prev=i?bases[i-1]:-1;
        pos=base==prev ? pos+1 : 1;
        const char *transition=!i?"first":base==prev?"repeat":"switch";
        unsigned char *b=mem+base*PAGE;
        unsigned char *target=b+addr*(stride?PAGE:LINE)+offset*LINE;
        const char *role="candidate";
        if(cal){
            _mm_clflush(target);
            _mm_mfence();
            if(i%2){load(target);role="hot";}else role="cold";
        }else if(spatial){
            unsigned char *train=same ? b : b+PAGE;
            for(int k=0;k<PAGE;k+=LINE) _mm_clflush(train+k);
            _mm_mfence();
            if(!anchor) for(int j=0;j<4;j++) op(train+pattern[j]*LINE);
            _mm_mfence();
            // Remove direct fills before the trigger in BOTH layouts.
            for(int k=0;k<PAGE;k+=LINE) _mm_clflush(b+k);
            _mm_mfence();
            operation trigger=silent ? none : (common ? load : op);
            trigger(b+4*LINE);
            if(q==4) role=trigger==none ? "untriggered" : "direct";
            else if(!anchor && used[q]) role="footprint";
        }else if(stride){
            for(int k=0;k<T;k++) _mm_clflush(b+k*s*PAGE);
            _mm_clflush(target);
            _mm_mfence();
            // Swap first two accesses, preserving footprint, last address and target.
            for(int k=0;k<T;k++){
                int index=(broken && k<2)?1-k:k;
                op(b+index*s*PAGE);
            }
            if(direct && op!=none) role="direct";
        }else{
            for(int k=0;k<span*PAGE;k+=LINE) _mm_clflush(b+k);
            _mm_mfence();
            // Replay trains separate pages and uses the same instruction for the anchor.
            for(int r=0;!anchor && r<T;r++){
                int page=replay?order[r]:0;
                for(int j=0;j<16;j++) op(b+page*PAGE+pattern[j]*LINE);
            }
            if(replay){_mm_mfence();op(b);}
            if(op!=none && (replay?q==0:used[q])) role="direct";
            else if(replay && !anchor && used[q]) role="footprint";
        }
        _mm_mfence();
        uint64_t dt=measure(target);
        fprintf(out,"%s,%d,%d,%d,%d,%d,%d,%d,%llu,%s,%s,%d,%d,%d,%s,%d,%d,%s,%d,%s,%d,%d\n",
            mode,T,stride?s:0,stride?0:l,stride?0:R,i,q,addr,
            (unsigned long long)dt,src,role,cpu,base,rotate,policy,variant,rep,
            arm,prev,transition,pos,stride?offset:q);
    }
    free(bases);
    munmap(mem,bytes);
    if(fflush(out)||ferror(out)||fclose(out)){perror("output");return 1;}
    return 0;
}
