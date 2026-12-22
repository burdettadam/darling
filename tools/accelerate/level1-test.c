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
    DECLARE_ALIAS(p,dot); DECLARE_ALIAS(p,asum); DECLARE_ALIAS(p,nrm2); \
    DECLARE_ALIAS(p,swap); DECLARE_ALIAS(p,rot); DECLARE_ALIAS(p,rotg)
DECLARE_REAL(s);
DECLARE_REAL(d);
#define DECLARE_COMPLEX(p, scale, asum, nrm2) \
    DECLARE_ALIAS(p,axpy); DECLARE_ALIAS(p,copy); DECLARE_ALIAS(p,scal); DECLARE_ALIAS(p,swap); \
    extern __typeof__(cblas_##scale) scale##_alias NEW_ALIAS(cblas_##scale); \
    extern __typeof__(cblas_##asum) asum##_alias NEW_ALIAS(cblas_##asum); \
    extern __typeof__(cblas_##nrm2) nrm2##_alias NEW_ALIAS(cblas_##nrm2)
DECLARE_COMPLEX(c,csscal,scasum,scnrm2);
DECLARE_COMPLEX(z,zdscal,dzasum,dznrm2);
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
    t u[]={1,99,2,99,3}, v[]={4,98,5,98,6}; \
    cblas_##p##swap(3,u,-2,v,2); \
    CHECK(u[0]==6 && u[2]==5 && u[4]==4 && v[0]==3 && v[2]==2 && v[4]==1); \
    p##swap##_alias(3,u,-2,v,2); \
    CHECK(u[0]==1 && u[2]==2 && u[4]==3 && v[0]==4 && v[2]==5 && v[4]==6); \
    cblas_##p##rot(3,u,2,v,-2,0,1); \
    CHECK(u[0]==6 && u[2]==5 && u[4]==4 && v[0]==-3 && v[2]==-2 && v[4]==-1); \
    p##rot##_alias(3,u,2,v,-2,0,-1); \
    CHECK(u[0]==1 && u[2]==2 && u[4]==3 && v[0]==4 && v[2]==5 && v[4]==6); \
    CHECK(u[1]==99 && u[3]==99 && v[1]==98 && v[3]==98); \
    cblas_##p##swap(0,NULL,1,NULL,1); \
    cblas_##p##rot(0,NULL,1,NULL,1,0,1); \
    t ra=3, rb=4, rc=0, rs=0; \
    cblas_##p##rotg(&ra,&rb,&rc,&rs); \
    CHECK(fabs(ra-5)<1e-6 && fabs(rb-5.0/3)<1e-6 && fabs(rc-.6)<1e-6 && fabs(rs-.8)<1e-6); \
    ra=3; rb=4; rc=0; rs=0; \
    p##rotg##_alias(&ra,&rb,&rc,&rs); \
    CHECK(fabs(ra-5)<1e-6 && fabs(rb-5.0/3)<1e-6 && fabs(rc-.6)<1e-6 && fabs(rs-.8)<1e-6); \
} while(0)
#define TEST_COMPLEX(p,t,scale,asum,nrm2) do { \
    t x[]={1,2,3,-4}, y[]={10,1,99,98,20,2}, alpha[]={0,1}; \
    cblas_##p##axpy(2,alpha,x,-1,y,2); \
    CHECK(y[0]==14 && y[1]==4 && y[4]==18 && y[5]==3 && y[2]==99 && y[3]==98); \
    p##axpy##_alias(2,alpha,x,-1,y,2); \
    CHECK(y[0]==18 && y[1]==7 && y[4]==16 && y[5]==4); \
    cblas_##p##copy(2,x,-1,y,2); \
    CHECK(y[0]==3 && y[1]==-4 && y[4]==1 && y[5]==2); \
    p##copy##_alias(2,x,1,y,2); \
    CHECK(y[0]==1 && y[1]==2 && y[4]==3 && y[5]==-4); \
    cblas_##p##scal(2,alpha,y,2); \
    CHECK(y[0]==-2 && y[1]==1 && y[4]==4 && y[5]==3); \
    p##scal##_alias(2,alpha,y,2); \
    CHECK(y[0]==-1 && y[1]==-2 && y[4]==-3 && y[5]==4); \
    cblas_##scale(2,-2,y,2); \
    CHECK(y[0]==2 && y[1]==4 && y[4]==6 && y[5]==-8); \
    scale##_alias(2,.5,y,2); \
    CHECK(y[0]==1 && y[1]==2 && y[4]==3 && y[5]==-4); \
    CHECK(cblas_##asum(2,x,1)==10 && asum##_alias(2,y,2)==10); \
    CHECK(fabs(cblas_##nrm2(2,x,1)-sqrt(30.0))<1e-6); \
    CHECK(fabs(nrm2##_alias(2,y,2)-sqrt(30.0))<1e-6); \
    cblas_##p##swap(2,x,-1,y,2); \
    CHECK(x[0]==3 && x[1]==-4 && x[2]==1 && x[3]==2); \
    CHECK(y[0]==3 && y[1]==-4 && y[4]==1 && y[5]==2); \
    p##swap##_alias(2,x,-1,y,2); \
    CHECK(x[0]==1 && x[1]==2 && x[2]==3 && x[3]==-4); \
    CHECK(y[0]==1 && y[1]==2 && y[4]==3 && y[5]==-4 && y[2]==99 && y[3]==98); \
    cblas_##p##axpy(0,NULL,NULL,1,NULL,1); \
    cblas_##p##copy(0,NULL,1,NULL,1); \
    cblas_##p##scal(2,alpha,x,-1); \
    scale##_alias(2,9,x,-1); \
    CHECK(x[0]==1 && x[1]==2 && x[2]==3 && x[3]==-4); \
    CHECK(cblas_##asum(2,x,-1)==0 && cblas_##nrm2(0,NULL,1)==0); \
} while(0)
int main(void) {
    TEST_REAL(s,float);
    TEST_REAL(d,double);
    TEST_COMPLEX(c,float,csscal,scasum,scnrm2);
    TEST_COMPLEX(z,double,zdscal,dzasum,dznrm2);
    float x[]={1e7f,1,-1e7f}, y[]={1,1,1};
    CHECK(cblas_dsdot(3,x,1,y,1)==1 && dsdot_alias(3,x,1,y,1)==1);
    CHECK(cblas_sdsdot(3,.5f,x,1,y,1)==1.5f && sdsdot_alias(3,.5f,x,1,y,1)==1.5f);
    CHECK(cblas_sdsdot(0,.25f,NULL,1,NULL,1)==.25f);
    puts("PASS typed real and complex CBLAS level-1 public and NEWLAPACK aliases");
    return 0;
}
