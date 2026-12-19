#define _GNU_SOURCE
#include <errno.h>
#include <immintrin.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#define PAGE 4096UL
#define CL 64UL
#define NPAGES 512
#define MAX_LINES 64
static volatile uint64_t sink;
static inline uint64_t ticks(void){unsigned aux;_mm_lfence();uint64_t t=__rdtscp(&aux);_mm_lfence();return t;}
static inline void dload(uint8_t*p){sink+=*(volatile uint8_t*)p;}
static inline uint64_t timed(uint8_t*p){uint64_t a=ticks();sink+=*(volatile uint8_t*)p;return ticks()-a;}
static void pin_cpu(int c){cpu_set_t s;CPU_ZERO(&s);CPU_SET(c,&s);if(sched_setaffinity(0,sizeof(s),&s))fprintf(stderr,"warning: affinity: %s\n",strerror(errno));}
static void usage(const char*p){fprintf(stderr,"%s --mode stride|region [options]\n  stride: --train-step N --stride-pages N\n  region: --train-step N --line-stride N --region-lines N\n  --trials N --cpu N --probe N --output FILE\n",p);}
int main(int ac,char**av){
 const char*mode="stride",*file=NULL;int train=8,sp=1,ls=1,rl=64,trials=100,cpu=-1,only=-1;
 for(int i=1;i<ac;i++){if(!strcmp(av[i],"--mode")&&i+1<ac)mode=av[++i];else if(!strcmp(av[i],"--train-step")&&i+1<ac)train=atoi(av[++i]);else if(!strcmp(av[i],"--stride-pages")&&i+1<ac)sp=atoi(av[++i]);else if(!strcmp(av[i],"--line-stride")&&i+1<ac)ls=atoi(av[++i]);else if(!strcmp(av[i],"--region-lines")&&i+1<ac)rl=atoi(av[++i]);else if(!strcmp(av[i],"--trials")&&i+1<ac)trials=atoi(av[++i]);else if(!strcmp(av[i],"--cpu")&&i+1<ac)cpu=atoi(av[++i]);else if(!strcmp(av[i],"--probe")&&i+1<ac)only=atoi(av[++i]);else if(!strcmp(av[i],"--output")&&i+1<ac)file=av[++i];else{usage(av[0]);return 2;}}
 if(strcmp(mode,"stride")&&strcmp(mode,"region")){usage(av[0]);return 2;}if(train<1||trials<1||cpu< -1){usage(av[0]);return 2;}
 if(!strcmp(mode,"stride")&&(sp<1||train*sp+64>=NPAGES)){fprintf(stderr,"bad stride parameters\n");return 2;}
 if(!strcmp(mode,"region")&&(rl<16||rl>MAX_LINES||ls<1||train>rl)){fprintf(stderr,"bad region parameters\n");return 2;}
 if(cpu>=0)pin_cpu(cpu);FILE*out=file?fopen(file,"w"):stdout;if(!out){perror(file);return 1;}
 fprintf(out,"mode,train_step,stride_pages,line_stride,region_lines,trial,probe,probe_addr,latency_cycles\n");
 size_t bytes=!strcmp(mode,"stride")?(size_t)NPAGES*PAGE:PAGE;uint8_t*m=mmap(NULL,bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);if(m==MAP_FAILED){perror("mmap");return 1;}
 for(size_t x=0;x<bytes;x+=PAGE)m[x]=1;_mm_mfence();
 static const int pat[]={0,3,7,8,12,15,19,20,27,31,36,40,45,51,57,63};
 for(int tr=0;tr<trials;tr++){
  for(size_t x=0;x<bytes;x+=CL)_mm_clflush(m+x);_mm_mfence();
  if(!strcmp(mode,"stride")){for(int i=0;i<train;i++)dload(m+(size_t)i*sp*PAGE);_mm_mfence();int first=only>=0?only:0,last=only>=0?only:31;for(int q=first;q<=last;q++){int page=(train+q)*sp;fprintf(out,"stride,%d,%d,0,0,%d,%d,%d,%llu\n",train,sp,tr,q,page,(unsigned long long)timed(m+(size_t)page*PAGE));}}
  else {for(int r=0;r<train;r++){for(int j=0;j<16;j++){int line=(pat[j]*ls)%rl;dload(m+(size_t)line*CL);}}_mm_mfence();int first=only>=0?only:0,last=only>=0?only:rl-1;for(int line=first;line<=last;line++){fprintf(out,"region,%d,0,%d,%d,%d,%d,%d,%llu\n",train,ls,rl,tr,line,line,(unsigned long long)timed(m+(size_t)line*CL));}}
  fflush(out);
 }
 if(file)fclose(out);munmap(m,bytes);return 0;
}
