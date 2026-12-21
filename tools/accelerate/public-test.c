// SPDX-License-Identifier: GPL-3.0-or-later
#include <BLAS/BLAS.h>
#include <vDSP/vDSP.h>
#include <math.h>
#include <stdio.h>
#if defined(__APPLE__)
#define NEW_ALIAS(sym) __asm__("_" #sym "$NEWLAPACK")
#else
#define NEW_ALIAS(sym) __asm__(#sym "$NEWLAPACK")
#endif
extern __typeof__(cblas_sgemm) gemm_s_alias NEW_ALIAS(cblas_sgemm);
extern __typeof__(cblas_dgemm) gemm_d_alias NEW_ALIAS(cblas_dgemm);
extern __typeof__(cblas_dgemv) gemv_d_alias NEW_ALIAS(cblas_dgemv);
extern __typeof__(cblas_dsyrk) syrk_d_alias NEW_ALIAS(cblas_dsyrk);
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); return 1; } } while (0)
int main(void) {
    float a[]={1,2,3,4,5,6}, b[]={7,8,9,10,11,12}, c[]={0,0,99,0,0,99};
    cblas_sgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,2,2,3,1,a,3,b,2,0,c,3);
    CHECK(c[0]==58 && c[1]==64 && c[2]==99 && c[3]==139 && c[4]==154 && c[5]==99);
    double ad[]={1,4,2,5,3,6}, bd[]={7,9,11,8,10,12}, cd[]={0,0,0,0};
    cblas_dgemm(CblasColMajor,CblasNoTrans,CblasNoTrans,2,2,3,1,ad,2,bd,3,0,cd,2);
    CHECK(cd[0]==58 && cd[1]==139 && cd[2]==64 && cd[3]==154);
    double dv[]={0,99,0}, dx[]={1,2,3};
    cblas_dgemv(CblasRowMajor,CblasNoTrans,2,3,1,(double[]){1,2,3,4,5,6},3,dx,-1,0,dv,2);
    CHECK(dv[0]==10 && dv[1]==99 && dv[2]==28);
    double dc[]={0,0,99,0,0,99};
    cblas_dsyrk(CblasRowMajor,CblasUpper,CblasNoTrans,2,3,1,(double[]){1,2,3,4,5,6},3,0,dc,3);
    CHECK(dc[0]==14 && dc[1]==32 && dc[2]==99 && dc[3]==0 && dc[4]==77 && dc[5]==99);
    gemm_s_alias(CblasRowMajor,CblasNoTrans,CblasNoTrans,2,2,3,1,a,3,b,2,0,c,3);
    CHECK(c[0]==58 && c[1]==64 && c[2]==99 && c[3]==139 && c[4]==154 && c[5]==99);
    gemm_d_alias(CblasColMajor,CblasNoTrans,CblasNoTrans,2,2,3,1,ad,2,bd,3,0,cd,2);
    CHECK(cd[0]==58 && cd[1]==139 && cd[2]==64 && cd[3]==154);
    gemv_d_alias(CblasRowMajor,CblasNoTrans,2,3,1,(double[]){1,2,3,4,5,6},3,dx,-1,0,dv,2);
    CHECK(dv[0]==10 && dv[1]==99 && dv[2]==28);
    syrk_d_alias(CblasRowMajor,CblasUpper,CblasNoTrans,2,3,1,(double[]){1,2,3,4,5,6},3,0,dc,3);
    CHECK(dc[0]==14 && dc[1]==32 && dc[2]==99 && dc[3]==0 && dc[4]==77 && dc[5]==99);
    enum {N=120};
    float r[N], i[N], re[N], im[N];
    for(int k=0;k<N;k++) { r[k]=sinf(k*.21f); i[k]=cosf(k*.11f); }
    vDSP_DFT_Setup f=vDSP_DFT_zop_CreateSetup(NULL,N,vDSP_DFT_FORWARD);
    vDSP_DFT_Setup z=vDSP_DFT_zop_CreateSetup(NULL,N,vDSP_DFT_INVERSE);
    CHECK(f && z);
    vDSP_DFT_Execute(f,r,i,re,im);
    vDSP_DFT_Execute(z,re,im,re,im);
    for(int k=0;k<N;k++) CHECK(fabs(re[k]/N-r[k])<1e-5 && fabs(im[k]/N-i[k])<1e-5);
    vDSP_DFT_DestroySetup(f); vDSP_DFT_DestroySetup(z);
    f=vDSP_DFT_zrop_CreateSetup(NULL,N,vDSP_DFT_FORWARD);
    z=vDSP_DFT_zrop_CreateSetup(NULL,N,vDSP_DFT_INVERSE);
    CHECK(f && z);
    vDSP_DFT_Execute(f,r,i,re,im);
    vDSP_DFT_Execute(z,re,im,re,im);
    for(int k=0;k<N/2;k++) CHECK(fabs(re[k]/(2*N)-r[k])<1e-5 && fabs(im[k]/(2*N)-i[k])<1e-5);
    vDSP_DFT_DestroySetup(f); vDSP_DFT_DestroySetup(z);
    puts("PASS public CBLAS GEMM/GEMV/SYRK legacy + NEWLAPACK aliases and mixed-radix vDSP DFT");
    return 0;
}
