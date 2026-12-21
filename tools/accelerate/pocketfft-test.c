// SPDX-License-Identifier: GPL-3.0-or-later
// Validate the private bundled PocketFFT adapter against independent references.
#include "pocketfft-adapter.h"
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
int main(void) { return fft(); }
