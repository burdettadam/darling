// SPDX-License-Identifier: GPL-3.0-or-later
// The same typed CBLAS calls run against the host facade and real Mach-O
// framework. Check the NEWLAPACK aliases use the same public interface.
#include <BLAS/BLAS.h>
#include <math.h>
#include <stdio.h>
#if defined(__APPLE__)
#define NEW_ALIAS(sym) __asm__("_" #sym "$NEWLAPACK")
#else
#define NEW_ALIAS(sym) __asm__(#sym "$NEWLAPACK")
#endif
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); return 1; } } while(0)
#define DECLARE_ALIAS(p,op) extern __typeof__(cblas_##p##op) p##op##_alias NEW_ALIAS(cblas_##p##op)
#define DECLARE_REAL(p) \
    DECLARE_ALIAS(p,axpy); DECLARE_ALIAS(p,copy); DECLARE_ALIAS(p,scal); \
    DECLARE_ALIAS(p,dot); DECLARE_ALIAS(p,asum); DECLARE_ALIAS(p,nrm2)
DECLARE_REAL(s);
DECLARE_REAL(d);
extern __typeof__(cblas_dsdot) dsdot_alias NEW_ALIAS(cblas_dsdot);
extern __typeof__(cblas_sdsdot) sdsdot_alias NEW_ALIAS(cblas_sdsdot);
#define TEST_REAL(p,t) do { \
    t x[]={1,-2,3}, y[]={10,99,20,99,30,99}; \
    cblas_##p##axpy(3,2,x,-1,y,2); \
    CHECK(y[0]==16 && y[2]==16 && y[4]==32 && y[1]==99 && y[5]==99); \
    CHECK(cblas_##p##dot(3,x,-1,y,2)==48 && p##dot##_alias(3,x,-1,y,2)==48); \
    CHECK(cblas_##p##asum(3,x,1)==6 && p##asum##_alias(3,x,1)==6); \
    CHECK(fabs(cblas_##p##nrm2(3,x,1)-sqrt(14.0))<1e-6); \
    CHECK(fabs(p##nrm2##_alias(3,x,1)-sqrt(14.0))<1e-6); \
    cblas_##p##scal(3,.5,y,2); \
    CHECK(y[0]==8 && y[2]==8 && y[4]==16 && y[1]==99); \
    p##scal##_alias(3,2,y,2); \
    CHECK(y[0]==16 && y[2]==16 && y[4]==32 && y[5]==99); \
    cblas_##p##copy(3,x,-1,y,2); \
    CHECK(y[0]==3 && y[2]==-2 && y[4]==1 && y[3]==99); \
    p##copy##_alias(3,x,1,y,2); \
    CHECK(y[0]==1 && y[2]==-2 && y[4]==3 && y[3]==99); \
    p##axpy##_alias(3,1,x,1,y,2); \
    CHECK(y[0]==2 && y[2]==-4 && y[4]==6 && y[5]==99); \
    CHECK(cblas_##p##dot(0,NULL,1,NULL,1)==0); \
    CHECK(cblas_##p##asum(3,x,-1)==0 && cblas_##p##nrm2(3,x,-1)==0); \
    cblas_##p##scal(3,9,x,-1); \
    CHECK(x[0]==1 && x[1]==-2 && x[2]==3); \
} while(0)
int main(void) {
    TEST_REAL(s,float);
    TEST_REAL(d,double);
    float x[]={1e7f,1,-1e7f}, y[]={1,1,1};
    CHECK(cblas_dsdot(3,x,1,y,1)==1 && dsdot_alias(3,x,1,y,1)==1);
    CHECK(cblas_sdsdot(3,.5f,x,1,y,1)==1.5f && sdsdot_alias(3,.5f,x,1,y,1)==1.5f);
    CHECK(cblas_sdsdot(0,.25f,NULL,1,NULL,1)==.25f);
    puts("PASS typed CBLAS level-1 public and NEWLAPACK aliases");
    return 0;
}
