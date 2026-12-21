// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise the real host libraries; a fallback/missing library is a failure.
#include "backend.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); return 1; } } while (0)
static int fft(void) {
    enum { N = 120, H = N/2 };
    float r[N*2], i[N*2], a[N*2], b[N*2], rr[N*2], ri[N*2];
    for (int k=0;k<N*2;k++) { r[k] = i[k] = a[k] = b[k] = rr[k] = ri[k] = -999; }
    for (int k=0;k<N;k++) { r[2*k] = sinf(k*.13f); i[2*k] = cosf(k*.31f); }
    CHECK(da_fft_complex(N,2,1,r,i,a,b));
    for (int k=0;k<N;k++) {
        double re=0, im=0;
        for(int j=0;j<N;j++) {
            double t=-2*acos(-1.0)*k*j/N;
            re += r[2*j]*cos(t)-i[2*j]*sin(t);
            im += r[2*j]*sin(t)+i[2*j]*cos(t);
        }
        CHECK(fabs(a[2*k]-re)<2e-4 && fabs(b[2*k]-im)<2e-4);
        CHECK(a[2*k+1]==-999 && b[2*k+1]==-999);
    }
    CHECK(da_fft_complex(N,2,0,a,b,rr,ri));
    for(int k=0;k<N;k++) CHECK(fabs(rr[2*k]/N-r[2*k])<1e-5 && fabs(ri[2*k]/N-i[2*k])<1e-5);
    CHECK(da_fft_complex(N,-2,1,r+2*(N-1),i+2*(N-1),rr+2*(N-1),ri+2*(N-1)));
    CHECK(da_fft_complex(N,-2,0,rr+2*(N-1),ri+2*(N-1),rr+2*(N-1),ri+2*(N-1)));
    for(int k=0;k<N;k++) CHECK(fabs(rr[2*k]/N-r[2*k])<1e-5 && fabs(ri[2*k]/N-i[2*k])<1e-5);
    CHECK(da_fft_real(N,2,1,r,i,a,b));
    for (int k=0;k<=H;k++) {
        double re=0, im=0;
        for(int j=0;j<H;j++) {
            double t=-2*acos(-1.0)*k*(2*j)/N, u=t-2*acos(-1.0)*k/N;
            re += 2*(r[2*j]*cos(t)+i[2*j]*cos(u));
            im += 2*(r[2*j]*sin(t)+i[2*j]*sin(u));
        }
        CHECK(fabs((k==H?b[0]:a[2*k])-re)<2e-4);
        if(k>0 && k<H) CHECK(fabs(b[2*k]-im)<2e-4);
    }
    CHECK(da_fft_real(N,2,0,a,b,rr,ri));
    for(int k=0;k<H;k++) CHECK(fabs(rr[2*k]/(2*N)-r[2*k])<1e-5 && fabs(ri[2*k]/(2*N)-i[2*k])<1e-5);
    CHECK(!da_fft_real(3,1,1,r,i,a,b));
    puts("PASS PocketFFT: complex, real, negative stride, packing, inverse, padding");
    return 0;
}
static int blas(void) {
    float a[]={1,2,3,4,5,6}, b[]={7,8,9,10,11,12}, c[]={0,0,99,0,0,99};
    CHECK(da_sgemm(101,111,111,2,2,3,1,a,3,b,2,0,c,3));
    CHECK(c[0]==58 && c[1]==64 && c[2]==99 && c[3]==139 && c[4]==154 && c[5]==99);
    double ad[]={1,4,2,5,3,6}, bd[]={7,9,11,8,10,12}, cd[]={0,0,0,0};
    CHECK(da_dgemm(102,111,111,2,2,3,1,ad,2,bd,3,0,cd,2));
    CHECK(cd[0]==58 && cd[1]==139 && cd[2]==64 && cd[3]==154);
    double dv[]={0,99,0}, dx[]={1,2,3};
    CHECK(da_dgemv(101,111,2,3,1, (double[]){1,2,3,4,5,6},3,dx,-1,0,dv,2));
    CHECK(dv[0]==10 && dv[1]==99 && dv[2]==28);
    double dc[]={0,0,99,0,0,99};
    CHECK(da_dsyrk(101,121,111,2,3,1,(double[]){1,2,3,4,5,6},3,0,dc,3));
    CHECK(dc[0]==14 && dc[1]==32 && dc[2]==99 && dc[3]==0 && dc[4]==77 && dc[5]==99);
    float loss[]={1e7f,1,-1e7f}, ones[]={1,1,1}, res[]={0};
    CHECK(da_sgemv_precise(101,111,1,3,1,loss,3,ones,1,0,res,1) && res[0]==1);
    float pair[]={1e7f,1,1e7f,1,1,-1}, triangle[]={0,0,99,0};
    CHECK(da_ssyrk_precise(101,121,111,2,3,1,pair,3,0,triangle,2));
    CHECK(triangle[1]==1 && triangle[2]==99);
    int info=-99, piv[2]; float p[]={4,1,1,3}, rhs[]={1,2};
    CHECK(da_sposv('L',2,1,p,2,rhs,2,&info) && info==0);
    CHECK(fabs(rhs[0]-1.0/11)<1e-6 && fabs(rhs[1]-7.0/11)<1e-6);
    float eig[]={2,1,1,2}, w[2], sw[64];
    CHECK(da_ssyev('V','U',2,eig,2,w,sw,64,&info) && info==0);
    CHECK(fabs(w[0]-1)<1e-6 && fabs(w[1]-3)<1e-6);
    double sym[]={0,1,1,0}, rb[]={1,2}, dw[64];
    CHECK(da_dsysv('U',2,1,sym,2,piv,rb,2,dw,64,&info) && info==0);
    CHECK(rb[0]==2 && rb[1]==1);
    double diag[]={3,0,0,2}, sing[2], u[4], vt[4];
    CHECK(da_dgesvd('A','A',2,2,diag,2,sing,u,2,vt,2,dw,64,&info) && info==0);
    CHECK(fabs(sing[0]-3)<1e-12 && fabs(sing[1]-2)<1e-12);
    puts("PASS OpenBLAS: GEMM, GEMV, SYRK, precise float cancellation, SPOSV, SSYEV, DSYSV, DGESVD");
    return 0;
}
static int yuv(void) {
    enum { W=7, H=3, ROW=32 };
    uint8_t src[ROW*H], dst[ROW*H], color[]={0x10,0x20,0x30,0x40}, map[]={3,1,0,2};
    memset(src,0xa5,sizeof src); memset(dst,0x5a,sizeof dst);
    CHECK(da_fill_argb(src,ROW,W,H,color));
    for(int y=0;y<H;y++) {
        for(int x=0;x<W;x++) CHECK(!memcmp(src+y*ROW+4*x,color,4));
        for(int x=4*W;x<ROW;x++) CHECK(src[y*ROW+x]==0xa5);
    }
    // Vary all pixels so a vector shuffle cannot accidentally cross pixel boundaries.
    for(int y=0;y<H;y++) for(int x=0;x<W*4;x++) src[y*ROW+x]=(uint8_t)(x+31*y);
    CHECK(da_permute_argb(src,ROW,dst,ROW,W,H,map));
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
    CHECK(da_scale_plane_half(plane,SROW,down,DROW,HW,HH));
    for(int y=0;y<HH;++y) {
        for(int x=0;x<HW;++x) {
            const uint8_t *p=plane+2*y*SROW+2*x;
            CHECK(down[y*DROW+x]==(p[0]+p[1]+p[SROW]+p[SROW+1]+2)/4);
        }
        for(int x=HW;x<DROW;++x) CHECK(down[y*DROW+x]==0xa5);
    }
    CHECK(!da_scale_plane_half(plane,1,down,DROW,HW,HH));
    puts("PASS libyuv: ARGB byte order, odd width, shuffle, row padding, exact 2:1 planar scaling");
    return 0;
}
int main(void) { return fft() || blas() || yuv(); }
