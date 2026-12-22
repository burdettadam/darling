// SPDX-License-Identifier: GPL-3.0-or-later
#include <BLAS/BLAS.h>
#include <vDSP/vDSP.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
static double seconds(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC,&t)) abort();
    return t.tv_sec + t.tv_nsec*1e-9;
}
static int cmp(const void *a,const void *b) { double aa=*(const double*)a,bb=*(const double*)b; return (aa>bb)-(aa<bb); }
static void report(const char *kind,int n,int iters,double t[5],double check) {
    qsort(t,5,sizeof(double),cmp);
    printf("%s,%d,%.1f,%.9g\n",kind,n,t[2]*1e9/iters,check);
}
static void matrix(int n) {
    float *a=malloc((size_t)n*n*sizeof(float)), *c=malloc((size_t)n*n*sizeof(float));
    float *x=malloc(n*sizeof(float)),*y=malloc(n*sizeof(float));
    if (!a||!c||!x||!y) abort();
    for(int i=0;i<n*n;i++) a[i]=(float)((i*17)%97-48)/32;
    for(int i=0;i<n;i++) x[i]=(float)((i*7)%43-21)/16;
    int reps=2000000/(n*n); if(reps<20) reps=20;
    double t[5];
    for(int order=CblasRowMajor;order<=CblasColMajor;order++) {
        cblas_sgemv(order,CblasNoTrans,n,n,1,a,n,x,1,0,y,1);
        for(int r=0;r<5;r++) {
            double start=seconds();
            for(int j=0;j<reps;j++) cblas_sgemv(order,CblasNoTrans,n,n,1,a,n,x,1,0,y,1);
            t[r]=seconds()-start;
        }
        report(order==CblasRowMajor?"sgemv_row":"sgemv_col",n,reps,t,y[n/2]);
    }
    reps=12000000/(n*n*n); if(reps<3) reps=3;
    cblas_ssyrk(CblasRowMajor,CblasUpper,CblasNoTrans,n,n,1,a,n,0,c,n);
    for(int r=0;r<5;r++) {
        double start=seconds();
        for(int j=0;j<reps;j++) cblas_ssyrk(CblasRowMajor,CblasUpper,CblasNoTrans,n,n,1,a,n,0,c,n);
        t[r]=seconds()-start;
    }
    report("ssyrk",n,reps,t,c[n/2]);
    free(a);free(c);free(x);free(y);
}
static void dft(int n) {
    float *a=malloc(n*sizeof(float)), *b=malloc(n*sizeof(float)),*r=malloc(n*sizeof(float)),*i=malloc(n*sizeof(float));
    if(!a||!b||!r||!i) abort();
    for(int j=0;j<n;j++) { a[j]=sinf(j*.13f); b[j]=cosf(j*.31f); }
    vDSP_DFT_Setup setup=vDSP_DFT_zop_CreateSetup(NULL,n,vDSP_DFT_FORWARD);
    if(!setup) abort();
    const int reps=100000/n+5; double t[5];
    vDSP_DFT_Execute(setup,a,b,r,i);
    for(int k=0;k<5;k++){
        double start=seconds();
        for(int j=0;j<reps;j++) vDSP_DFT_Execute(setup,a,b,r,i);
        t[k]=seconds()-start;
    }
    report("dft_complex",n,reps,t,r[n/6]);
    vDSP_DFT_DestroySetup(setup);
    setup=vDSP_DFT_zrop_CreateSetup(NULL,n,vDSP_DFT_FORWARD);
    if(!setup) abort();
    vDSP_DFT_Execute(setup,a,b,r,i);
    for(int k=0;k<5;k++){
        double start=seconds();
        for(int j=0;j<reps;j++) vDSP_DFT_Execute(setup,a,b,r,i);
        t[k]=seconds()-start;
    }
    report("dft_real",n,reps,t,r[n/6]);
    vDSP_DFT_DestroySetup(setup);free(a);free(b);free(r);free(i);
}
int main(void) {
    for(int n=8;n<=256;n*=2) matrix(n);
    dft(120);dft(960);dft(3840);
    return 0;
}
