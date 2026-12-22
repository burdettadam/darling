// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise the real host libraries; a fallback/missing library is a failure.
#include "backend.h"
// One test body, two invocation paths: the direct ELF test uses the public
// companion ABI; the guest test supplies the actual loader call instead.
#ifndef DA_TEST_CALL
#define DA_TEST_CALL(name, ...) da_##name(__VA_ARGS__)
#endif
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); return 1; } } while (0)
static int blas(void) {
    float a[]={1,2,3,4,5,6}, b[]={7,8,9,10,11,12}, c[]={0,0,99,0,0,99};
    CHECK(DA_TEST_CALL(sgemm, 101,111,111,2,2,3,1,a,3,b,2,0,c,3));
    CHECK(c[0]==58 && c[1]==64 && c[2]==99 && c[3]==139 && c[4]==154 && c[5]==99);
    double ad[]={1,4,2,5,3,6}, bd[]={7,9,11,8,10,12}, cd[]={0,0,0,0};
    CHECK(DA_TEST_CALL(dgemm, 102,111,111,2,2,3,1,ad,2,bd,3,0,cd,2));
    CHECK(cd[0]==58 && cd[1]==139 && cd[2]==64 && cd[3]==154);
    double dv[]={0,99,0}, dx[]={1,2,3};
    CHECK(DA_TEST_CALL(dgemv, 101,111,2,3,1, (double[]){1,2,3,4,5,6},3,dx,-1,0,dv,2));
    CHECK(dv[0]==10 && dv[1]==99 && dv[2]==28);
    double dc[]={0,0,99,0,0,99};
    CHECK(DA_TEST_CALL(dsyrk, 101,121,111,2,3,1,(double[]){1,2,3,4,5,6},3,0,dc,3));
    CHECK(dc[0]==14 && dc[1]==32 && dc[2]==99 && dc[3]==0 && dc[4]==77 && dc[5]==99);
    float loss[]={1e7f,1,-1e7f}, ones[]={1,1,1}, res[]={0};
    CHECK(DA_TEST_CALL(sgemv_precise, 101,111,1,3,1,loss,3,ones,1,0,res,1) && res[0]==1);
    float pair[]={1e7f,1,1e7f,1,1,-1}, triangle[]={0,0,99,0};
    CHECK(DA_TEST_CALL(ssyrk_precise, 101,121,111,2,3,1,pair,3,0,triangle,2));
    CHECK(triangle[1]==1 && triangle[2]==99);
    int info=-99, piv[2]; float p[]={4,1,1,3}, rhs[]={1,2};
    CHECK(DA_TEST_CALL(sposv, 'L',2,1,p,2,rhs,2,&info) && info==0);
    CHECK(fabs(rhs[0]-1.0/11)<1e-6 && fabs(rhs[1]-7.0/11)<1e-6);
    float eig[]={2,1,1,2}, w[2], sw[64];
    CHECK(DA_TEST_CALL(ssyev, 'V','U',2,eig,2,w,sw,64,&info) && info==0);
    CHECK(fabs(w[0]-1)<1e-6 && fabs(w[1]-3)<1e-6);
    double sym[]={0,1,1,0}, rb[]={1,2}, dw[64];
    CHECK(DA_TEST_CALL(dsysv, 'U',2,1,sym,2,piv,rb,2,dw,64,&info) && info==0);
    CHECK(rb[0]==2 && rb[1]==1);
    double diag[]={3,0,0,2}, sing[2], u[4], vt[4];
    CHECK(DA_TEST_CALL(dgesvd, 'A','A',2,2,diag,2,sing,u,2,vt,2,dw,64,&info) && info==0);
    CHECK(fabs(sing[0]-3)<1e-12 && fabs(sing[1]-2)<1e-12);
    // Real provider level-1 routines, including negative increments and
    // gaps that must never be written.
#define CHECK_L1(p,t) do { \
    t x[] = {1,-2,3}, y[] = {10,99,20,99,30,99}, result=-99; \
    CHECK(DA_TEST_CALL(p##axpy, 3,2,x,-1,y,2)); \
    CHECK(y[0]==16 && y[2]==16 && y[4]==32 && y[1]==99 && y[5]==99); \
    CHECK(DA_TEST_CALL(p##dot, 3,x,-1,y,2,&result) && result==48); \
    CHECK(DA_TEST_CALL(p##asum, 3,x,1,&result) && result==6); \
    CHECK(DA_TEST_CALL(p##nrm2, 3,x,1,&result) && fabs(result-sqrt(14.0))<1e-6); \
    CHECK(DA_TEST_CALL(p##scal, 3,.5,y,2) && y[0]==8 && y[2]==8 && y[4]==16 && y[1]==99); \
    CHECK(DA_TEST_CALL(p##copy, 3,x,-1,y,2) && y[0]==3 && y[2]==-2 && y[4]==1 && y[3]==99); \
    t u[]={1,99,2,99,3}, v[]={4,98,5,98,6}; \
    CHECK(DA_TEST_CALL(p##swap, 3,u,-2,v,2)); \
    CHECK(u[0]==6 && u[2]==5 && u[4]==4 && v[0]==3 && v[2]==2 && v[4]==1); \
    CHECK(DA_TEST_CALL(p##rot, 3,u,2,v,-2,0,1)); \
    CHECK(u[0]==1 && u[2]==2 && u[4]==3 && v[0]==-4 && v[2]==-5 && v[4]==-6); \
    CHECK(u[1]==99 && u[3]==99 && v[1]==98 && v[3]==98); \
    t ra=3, rb=4, rc=0, rs=0; \
    CHECK(DA_TEST_CALL(p##rotg, &ra,&rb,&rc,&rs)); \
    CHECK(fabs(ra-5)<1e-6 && fabs(rb-5.0/3)<1e-6 && fabs(rc-.6)<1e-6 && fabs(rs-.8)<1e-6); \
} while(0)
    CHECK_L1(s,float);
    CHECK_L1(d,double);
#undef CHECK_L1
    // Confirm each complex provider symbol executed (no guest facade fallback).
#define CHECK_COMPLEX(p,t,scale,asum,nrm2) do { \
    t x[]={3,4}, y[]={0,0}, alpha[]={0,1}, result=-1; \
    CHECK(DA_TEST_CALL(p##copy, 1,x,1,y,1) && y[0]==3 && y[1]==4); \
    CHECK(DA_TEST_CALL(p##axpy, 1,alpha,x,1,y,1) && y[0]==-1 && y[1]==7); \
    CHECK(DA_TEST_CALL(p##swap, 1,x,1,y,1) && y[0]==3 && y[1]==4); \
    CHECK(DA_TEST_CALL(p##scal, 1,alpha,y,1) && y[0]==-4 && y[1]==3); \
    CHECK(DA_TEST_CALL(scale, 1,2,y,1) && y[0]==-8 && y[1]==6); \
    CHECK(DA_TEST_CALL(asum, 1,y,1,&result) && result==14); \
    CHECK(DA_TEST_CALL(nrm2, 1,y,1,&result) && fabs(result-10)<1e-6); \
} while(0)
    CHECK_COMPLEX(c,float,csscal,scasum,scnrm2);
    CHECK_COMPLEX(z,double,zdscal,dzasum,dznrm2);
#undef CHECK_COMPLEX
    double dot=-1;
    float sdot=-1;
    CHECK(DA_TEST_CALL(dsdot, 3,loss,1,ones,1,&dot) && dot==1);
    CHECK(DA_TEST_CALL(sdsdot, 3,.5f,loss,1,ones,1,&sdot) && sdot==1.5f);
    puts("PASS OpenBLAS: GEMM, GEMV, SYRK, precise float cancellation, SPOSV, SSYEV, DSYSV, DGESVD");
    puts("PASS OpenBLAS: typed level-1 real copy, AXPY, SCAL, DOT, ASUM, NRM2, SWAP, ROT, ROTG and mixed precision");
    puts("PASS OpenBLAS: complex copy, AXPY, SWAP, complex/real SCAL, ASUM and NRM2");
    return 0;
}
static int yuv(void) {
    enum { W=7, H=3, ROW=32 };
    uint8_t src[ROW*H], dst[ROW*H], color[]={0x10,0x20,0x30,0x40}, map[]={3,1,0,2};
    memset(src,0xa5,sizeof src); memset(dst,0x5a,sizeof dst);
    CHECK(DA_TEST_CALL(fill_argb, src,ROW,W,H,color));
    for(int y=0;y<H;y++) {
        for(int x=0;x<W;x++) CHECK(!memcmp(src+y*ROW+4*x,color,4));
        for(int x=4*W;x<ROW;x++) CHECK(src[y*ROW+x]==0xa5);
    }
    // Vary all pixels so a vector shuffle cannot accidentally cross pixel boundaries.
    for(int y=0;y<H;y++) for(int x=0;x<W*4;x++) src[y*ROW+x]=(uint8_t)(x+31*y);
    CHECK(DA_TEST_CALL(permute_argb, src,ROW,dst,ROW,W,H,map));
    for(int y=0;y<H;y++) {
        for(int x=0;x<W;x++) for(int k=0;k<4;k++) CHECK(dst[y*ROW+4*x+k]==src[y*ROW+4*x+map[k]]);
        for(int x=4*W;x<ROW;x++) CHECK(dst[y*ROW+x]==0x5a);
    }
    // Exact half-size planar dimensions and padding, including SIMD/tail widths.
    enum { HW=79, HH=23, SROW=2*HW+13, DROW=HW+9 };
    uint8_t plane[SROW*HH*2], down[DROW*HH];
    uint32_t state=0x286713;
    for(size_t j=0;j<sizeof plane;++j) { state=1664525u*state+1013904223u; plane[j]=(uint8_t)(state>>24); }
    memset(down,0xa5,sizeof down);
    CHECK(DA_TEST_CALL(scale_plane_half, plane,SROW,down,DROW,HW,HH));
    for(int y=0;y<HH;++y) {
        for(int x=0;x<HW;++x) {
            const uint8_t *p=plane+2*y*SROW+2*x;
            CHECK(down[y*DROW+x]==(p[0]+p[1]+p[SROW]+p[SROW+1]+2)/4);
        }
        for(int x=HW;x<DROW;++x) CHECK(down[y*DROW+x]==0xa5);
    }
    CHECK(!DA_TEST_CALL(scale_plane_half, plane,1,down,DROW,HW,HH));
    puts("PASS libyuv: ARGB byte order, odd width, shuffle, row padding, exact 2:1 planar scaling");
    return 0;
}
int main(void) { return blas() || yuv(); }
