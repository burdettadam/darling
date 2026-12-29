/*
 * This file is part of Darling.
 *
 * Copyright (C) 2026 Darling Developers
 *
 * Darling is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * Darling is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with Darling.  If not, see <http://www.gnu.org/licenses/>.
 */

/*
 * Clean-room CBLAS implementations for cblas_sgemv, cblas_ssyrk, cblas_daxpy,
 * cblas_ddot and cblas_dgemm, exporting both standard and $NEWLAPACK symbols per the
 * public Xcode 26.3 macOS SDK vecLib cblas_new.h and Netlib CBLAS spec.
 */

#include <BLAS/BLAS.h>
#include "../../../accelerate_backend.h"

#include <stddef.h>
#include <stdio.h>

#if defined(__APPLE__)
#define BLAS_NEWLAPACK_ASM(sym) __asm__("_" #sym "$NEWLAPACK")
#else
#define BLAS_NEWLAPACK_ASM(sym) __asm__(#sym "$NEWLAPACK")
#endif

static void blas_report_param_error(const char* func, const char* param, int value)
{
	fprintf(stderr, "vecLib BLAS: %s invalid parameter %s (%d)\n", func, param, value);
}

static void blas_report_null_error(const char* func, const char* param)
{
	fprintf(stderr, "vecLib BLAS: %s unexpected NULL pointer for %s\n", func, param);
}

static inline int blas_max1(int n)
{
	return n > 1 ? n : 1;
}

static inline int blas_valid_order(enum CBLAS_ORDER order)
{
	return order == CblasRowMajor || order == CblasColMajor;
}

static inline int blas_valid_trans(enum CBLAS_TRANSPOSE trans)
{
	return trans == CblasNoTrans || trans == CblasTrans || trans == CblasConjTrans;
}

static inline int blas_valid_uplo(enum CBLAS_UPLO uplo)
{
	return uplo == CblasUpper || uplo == CblasLower;
}

static inline ptrdiff_t blas_vec_start(int len, int inc)
{
	if (inc > 0)
		return 0;
	return (ptrdiff_t)(len - 1) * (-(ptrdiff_t)inc);
}

static inline float blas_mat_get(enum CBLAS_ORDER order, const float* mat,
                                 int ld, int row, int col)
{
	if (order == CblasColMajor)
		return mat[(ptrdiff_t)row + (ptrdiff_t)col * ld];
	return mat[(ptrdiff_t)row * ld + (ptrdiff_t)col];
}

static inline float* blas_mat_ptr(enum CBLAS_ORDER order, float* mat,
                                  int ld, int row, int col)
{
	if (order == CblasColMajor)
		return &mat[(ptrdiff_t)row + (ptrdiff_t)col * ld];
	return &mat[(ptrdiff_t)row * ld + (ptrdiff_t)col];
}

static inline void blas_scale_elem(float* dst, float beta)
{
	if (beta == 0.0f)
		*dst = 0.0f;
	else
		*dst = (float)((double)beta * (double)(*dst));
}

static inline void blas_axpy_elem(float* dst, float alpha, double sum, float beta)
{
	double scaled = (double)alpha * sum;
	if (beta == 0.0f)
		*dst = (float)scaled;
	else if (beta == 1.0f)
		*dst = (float)(scaled + (double)(*dst));
	else
		*dst = (float)(scaled + (double)beta * (double)(*dst));
}

/* Candidate threshold is kept explicit so the benchmark can test both paths. */
#ifndef DARLING_ACCELERATE_GEMV_MIN
#define DARLING_ACCELERATE_GEMV_MIN 32
#endif
#ifndef DARLING_ACCELERATE_SYRK_MIN
#define DARLING_ACCELERATE_SYRK_MIN 32
#endif
static void sgemv_core(enum CBLAS_ORDER Order, enum CBLAS_TRANSPOSE TransA,
                       int M, int N, float alpha, const float* A, int lda,
                       const float* X, int incX, float beta, float* Y, int incY)
{
	int expected_lda;
	int lenX;
	int lenY;
	ptrdiff_t ix0;
	ptrdiff_t iy0;

	if (!blas_valid_order(Order))
	{
		blas_report_param_error("cblas_sgemv", "Order", (int)Order);
		return;
	}
	if (!blas_valid_trans(TransA))
	{
		blas_report_param_error("cblas_sgemv", "TransA", (int)TransA);
		return;
	}
	if (M < 0)
	{
		blas_report_param_error("cblas_sgemv", "M", M);
		return;
	}
	if (N < 0)
	{
		blas_report_param_error("cblas_sgemv", "N", N);
		return;
	}
	if (incX == 0)
	{
		blas_report_param_error("cblas_sgemv", "incX", incX);
		return;
	}
	if (incY == 0)
	{
		blas_report_param_error("cblas_sgemv", "incY", incY);
		return;
	}
	expected_lda = blas_max1(Order == CblasColMajor ? M : N);
	if (lda < expected_lda)
	{
		blas_report_param_error("cblas_sgemv", "lda", lda);
		return;
	}

	if (M == 0 || N == 0 || (alpha == 0.0f && beta == 1.0f))
		return;

	lenX = (TransA == CblasNoTrans) ? N : M;
	lenY = (TransA == CblasNoTrans) ? M : N;
	ix0 = blas_vec_start(lenX, incX);
	iy0 = blas_vec_start(lenY, incY);

	if (Y == NULL)
	{
		blas_report_null_error("cblas_sgemv", "Y");
		return;
	}

	if (alpha == 0.0f)
	{
		for (int i = 0; i < lenY; i++)
			blas_scale_elem(&Y[iy0 + (ptrdiff_t)i * incY], beta);
		return;
	}

	if (A == NULL)
	{
		blas_report_null_error("cblas_sgemv", "A");
		return;
	}
	if (X == NULL)
	{
		blas_report_null_error("cblas_sgemv", "X");
		return;
	}

    /* Unit-stride dot vectors are the benchmarked fast case. The forced
     * qualification build uses MIN=0 and exercises all valid layouts. */
    if (lenX >= DARLING_ACCELERATE_GEMV_MIN &&
        (DARLING_ACCELERATE_GEMV_MIN == 0 ||
         (incX == 1 && incY == 1 && ((Order == CblasRowMajor) == (TransA == CblasNoTrans)))) &&
        DA_TRY(sgemv_precise, Order, TransA, M, N, alpha, A, lda, X, incX, beta, Y, incY))
        return;

	for (int i = 0; i < lenY; i++)
	{
		double sum = 0.0;
		for (int j = 0; j < lenX; j++)
		{
			float a_ij = (TransA == CblasNoTrans)
				? blas_mat_get(Order, A, lda, i, j)
				: blas_mat_get(Order, A, lda, j, i);
			float x_j = X[ix0 + (ptrdiff_t)j * incX];
			sum += (double)a_ij * (double)x_j;
		}
		blas_axpy_elem(&Y[iy0 + (ptrdiff_t)i * incY], alpha, sum, beta);
	}
}

static void ssyrk_core(enum CBLAS_ORDER Order, enum CBLAS_UPLO Uplo,
                       enum CBLAS_TRANSPOSE Trans, int N, int K,
                       float alpha, const float* A, int lda,
                       float beta, float* C, int ldc)
{
	int nrowA;
	int expected_lda;
	int expected_ldc;

	if (!blas_valid_order(Order))
	{
		blas_report_param_error("cblas_ssyrk", "Order", (int)Order);
		return;
	}
	if (!blas_valid_uplo(Uplo))
	{
		blas_report_param_error("cblas_ssyrk", "Uplo", (int)Uplo);
		return;
	}
	if (!blas_valid_trans(Trans))
	{
		blas_report_param_error("cblas_ssyrk", "Trans", (int)Trans);
		return;
	}
	if (N < 0)
	{
		blas_report_param_error("cblas_ssyrk", "N", N);
		return;
	}
	if (K < 0)
	{
		blas_report_param_error("cblas_ssyrk", "K", K);
		return;
	}
	if (Order == CblasColMajor)
		nrowA = (Trans == CblasNoTrans) ? N : K;
	else
		nrowA = (Trans == CblasNoTrans) ? K : N;
	expected_lda = blas_max1(nrowA);
	if (lda < expected_lda)
	{
		blas_report_param_error("cblas_ssyrk", "lda", lda);
		return;
	}
	expected_ldc = blas_max1(N);
	if (ldc < expected_ldc)
	{
		blas_report_param_error("cblas_ssyrk", "ldc", ldc);
		return;
	}

	if (N == 0 || ((alpha == 0.0f || K == 0) && beta == 1.0f))
		return;

	if (C == NULL)
	{
		blas_report_null_error("cblas_ssyrk", "C");
		return;
	}

	if (alpha == 0.0f || K == 0)
	{
		for (int i = 0; i < N; i++)
		{
			int j_begin = (Uplo == CblasUpper) ? i : 0;
			int j_end = (Uplo == CblasUpper) ? N : (i + 1);
			for (int j = j_begin; j < j_end; j++)
				blas_scale_elem(blas_mat_ptr(Order, C, ldc, i, j), beta);
		}
		return;
	}

	if (A == NULL)
	{
		blas_report_null_error("cblas_ssyrk", "A");
		return;
	}

    if (N >= DARLING_ACCELERATE_SYRK_MIN && K >= DARLING_ACCELERATE_SYRK_MIN &&
        DA_TRY(ssyrk_precise, Order, Uplo, Trans, N, K, alpha, A, lda, beta, C, ldc))
        return;

	for (int i = 0; i < N; i++)
	{
		int j_begin = (Uplo == CblasUpper) ? i : 0;
		int j_end = (Uplo == CblasUpper) ? N : (i + 1);
		for (int j = j_begin; j < j_end; j++)
		{
			double sum = 0.0;
			for (int p = 0; p < K; p++)
			{
				float a_ip = (Trans == CblasNoTrans)
					? blas_mat_get(Order, A, lda, i, p)
					: blas_mat_get(Order, A, lda, p, i);
				float a_jp = (Trans == CblasNoTrans)
					? blas_mat_get(Order, A, lda, j, p)
					: blas_mat_get(Order, A, lda, p, j);
				sum += (double)a_ip * (double)a_jp;
			}
			blas_axpy_elem(blas_mat_ptr(Order, C, ldc, i, j), alpha, sum, beta);
		}
	}
}

void cblas_sgemv(const enum CBLAS_ORDER Order, const enum CBLAS_TRANSPOSE TransA,
                 const int M, const int N, const float alpha, const float* A,
                 const int lda, const float* X, const int incX, const float beta,
                 float* Y, const int incY)
{
	sgemv_core(Order, TransA, M, N, alpha, A, lda, X, incX, beta, Y, incY);
}

void cblas_sgemv_newlapack(const enum CBLAS_ORDER Order, const enum CBLAS_TRANSPOSE TransA,
                           const int M, const int N, const float alpha, const float* A,
                           const int lda, const float* X, const int incX, const float beta,
                           float* Y, const int incY) BLAS_NEWLAPACK_ASM(cblas_sgemv);

void cblas_sgemv_newlapack(const enum CBLAS_ORDER Order, const enum CBLAS_TRANSPOSE TransA,
                           const int M, const int N, const float alpha, const float* A,
                           const int lda, const float* X, const int incX, const float beta,
                           float* Y, const int incY)
{
	sgemv_core(Order, TransA, M, N, alpha, A, lda, X, incX, beta, Y, incY);
}

void cblas_ssyrk(const enum CBLAS_ORDER Order, const enum CBLAS_UPLO Uplo,
                 const enum CBLAS_TRANSPOSE Trans, const int N, const int K,
                 const float alpha, const float* A, const int lda, const float beta,
                 float* C, const int ldc)
{
	ssyrk_core(Order, Uplo, Trans, N, K, alpha, A, lda, beta, C, ldc);
}

void cblas_ssyrk_newlapack(const enum CBLAS_ORDER Order, const enum CBLAS_UPLO Uplo,
                           const enum CBLAS_TRANSPOSE Trans, const int N, const int K,
                           const float alpha, const float* A, const int lda, const float beta,
                           float* C, const int ldc) BLAS_NEWLAPACK_ASM(cblas_ssyrk);

void cblas_ssyrk_newlapack(const enum CBLAS_ORDER Order, const enum CBLAS_UPLO Uplo,
                           const enum CBLAS_TRANSPOSE Trans, const int N, const int K,
                           const float alpha, const float* A, const int lda, const float beta,
                           float* C, const int ldc)
{
	ssyrk_core(Order, Uplo, Trans, N, K, alpha, A, lda, beta, C, ldc);
}

/* These two public CBLAS entries were stubs. Keep typed LP64 signatures at the
 * guest boundary and forward only after validating dimensions and buffers. */
#define GEMM_IMPL(prefix, type) \
void cblas_##prefix##gemm(enum CBLAS_ORDER order, enum CBLAS_TRANSPOSE ta, enum CBLAS_TRANSPOSE tb, \
    int m, int n, int k, type alpha, const type *a, int lda, const type *b, int ldb, \
    type beta, type *c, int ldc) { \
    if (!blas_valid_order(order) || !blas_valid_trans(ta) || !blas_valid_trans(tb) || \
        m < 0 || n < 0 || k < 0) { \
        blas_report_param_error("cblas_" #prefix "gemm", "order/transpose/dimensions", -1); return; } \
    int ma = order == CblasColMajor ? (ta == CblasNoTrans ? m : k) : (ta == CblasNoTrans ? k : m); \
    int mb = order == CblasColMajor ? (tb == CblasNoTrans ? k : n) : (tb == CblasNoTrans ? n : k); \
    if (lda < blas_max1(ma) || ldb < blas_max1(mb) || ldc < blas_max1(order == CblasColMajor ? m : n)) { \
        blas_report_param_error("cblas_" #prefix "gemm", "leading dimension", -1); return; } \
    if (!m || !n || ((alpha == 0 || k == 0) && beta == 1)) return; \
    if (!c || (alpha != 0 && k && (!a || !b))) { \
        blas_report_null_error("cblas_" #prefix "gemm", "matrix"); return; } \
    if (alpha == 0 || k == 0) { \
        for (int i=0; i<m; ++i) for (int j=0; j<n; ++j) { \
            type *p = c + (order == CblasColMajor ? (ptrdiff_t)j*ldc+i : (ptrdiff_t)i*ldc+j); \
            *p = beta == 0 ? 0 : beta * *p; \
        } return; \
    } \
    if (!DA_TRY(prefix##gemm, order, ta == CblasConjTrans ? CblasTrans : ta, \
            tb == CblasConjTrans ? CblasTrans : tb, m, n, k, alpha, a, lda, b, ldb, beta, c, ldc)) \
        fprintf(stderr, "vecLib BLAS: cblas_" #prefix "gemm requires the OpenBLAS backend\n"); \
}
GEMM_IMPL(s, float)
#undef GEMM_IMPL

/* Double-precision GEMV/SYRK were unimplemented; validate the public CBLAS
 * dimensions before dispatch. Inactive operations still require no backend. */
void cblas_dgemv(enum CBLAS_ORDER order, enum CBLAS_TRANSPOSE trans, int m, int n,
    double alpha, const double *a, int lda, const double *x, int incx, double beta, double *y, int incy)
{
    if (!blas_valid_order(order) || !blas_valid_trans(trans) || m < 0 || n < 0 ||
        !incx || !incy || lda < blas_max1(order == CblasColMajor ? m : n)) {
        blas_report_param_error("cblas_dgemv","dimensions/stride", -1); return;
    }
    if (!m || !n || (alpha == 0 && beta == 1)) return;
    if (!y || (alpha != 0 && (!a || !x))) { blas_report_null_error("cblas_dgemv","matrix/vector"); return; }
    if (alpha == 0) {
        int ny = trans == CblasNoTrans ? m : n;
        ptrdiff_t y0 = blas_vec_start(ny, incy);
        for (int i=0; i<ny; ++i) {
            double *p = y+y0+(ptrdiff_t)i*incy;
            *p = beta == 0 ? 0 : beta * *p;
        }
        return;
    }
    if (!DA_TRY(dgemv,order,trans == CblasConjTrans ? CblasTrans : trans,m,n,alpha,a,lda,x,incx,beta,y,incy))
        fprintf(stderr,"vecLib BLAS: cblas_dgemv requires the OpenBLAS backend\n");
}
void cblas_dsyrk(enum CBLAS_ORDER order, enum CBLAS_UPLO uplo, enum CBLAS_TRANSPOSE trans,
    int n, int k, double alpha, const double *a, int lda, double beta, double *c, int ldc)
{
    const int rows = order == CblasColMajor ? (trans == CblasNoTrans ? n : k) : (trans == CblasNoTrans ? k : n);
    if (!blas_valid_order(order) || !blas_valid_uplo(uplo) || !blas_valid_trans(trans) ||
        n < 0 || k < 0 || lda < blas_max1(rows) || ldc < blas_max1(n)) {
        blas_report_param_error("cblas_dsyrk","dimensions/stride", -1); return;
    }
    if (!n || ((alpha == 0 || !k) && beta == 1)) return;
    if (!c || (alpha != 0 && k && !a)) { blas_report_null_error("cblas_dsyrk","matrix"); return; }
    if (alpha == 0 || !k) {
        for (int i=0; i<n; ++i) for (int j=uplo == CblasUpper ? i : 0; j<(uplo == CblasUpper ? n : i+1); ++j) {
            double *p = c+(order == CblasColMajor ? (ptrdiff_t)j*ldc+i : (ptrdiff_t)i*ldc+j);
            *p = beta == 0 ? 0 : beta * *p;
        }
        return;
    }
    if (!DA_TRY(dsyrk,order,uplo,trans == CblasConjTrans ? CblasTrans : trans,n,k,alpha,a,lda,beta,c,ldc))
        fprintf(stderr,"vecLib BLAS: cblas_dsyrk requires the OpenBLAS backend\n");
}

/* The newer SDK's LP64 entry points use these Mach-O symbol spellings.
 * Forward to the same validated facade; never introduce a second kernel. */
#define GEMM_NEW_ALIAS(prefix, type) \
void cblas_##prefix##gemm_newlapack(enum CBLAS_ORDER order, enum CBLAS_TRANSPOSE ta, enum CBLAS_TRANSPOSE tb, \
    int m, int n, int k, type alpha, const type *a, int lda, const type *b, int ldb, \
    type beta, type *c, int ldc) BLAS_NEWLAPACK_ASM(cblas_##prefix##gemm); \
void cblas_##prefix##gemm_newlapack(enum CBLAS_ORDER order, enum CBLAS_TRANSPOSE ta, enum CBLAS_TRANSPOSE tb, \
    int m, int n, int k, type alpha, const type *a, int lda, const type *b, int ldb, \
    type beta, type *c, int ldc) { \
    cblas_##prefix##gemm(order,ta,tb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc); \
}
GEMM_NEW_ALIAS(s,float)
#undef GEMM_NEW_ALIAS

void cblas_dgemv_newlapack(enum CBLAS_ORDER order, enum CBLAS_TRANSPOSE trans, int m, int n,
    double alpha, const double *a, int lda, const double *x, int incx, double beta,
    double *y, int incy) BLAS_NEWLAPACK_ASM(cblas_dgemv);
void cblas_dgemv_newlapack(enum CBLAS_ORDER order, enum CBLAS_TRANSPOSE trans, int m, int n,
    double alpha, const double *a, int lda, const double *x, int incx, double beta, double *y, int incy) {
    cblas_dgemv(order,trans,m,n,alpha,a,lda,x,incx,beta,y,incy);
}
void cblas_dsyrk_newlapack(enum CBLAS_ORDER order, enum CBLAS_UPLO uplo, enum CBLAS_TRANSPOSE trans,
    int n, int k, double alpha, const double *a, int lda, double beta,
    double *c, int ldc) BLAS_NEWLAPACK_ASM(cblas_dsyrk);
void cblas_dsyrk_newlapack(enum CBLAS_ORDER order, enum CBLAS_UPLO uplo, enum CBLAS_TRANSPOSE trans,
    int n, int k, double alpha, const double *a, int lda, double beta, double *c, int ldc) {
    cblas_dsyrk(order,uplo,trans,n,k,alpha,a,lda,beta,c,ldc);
}


// Typed level-1 facades replace the pointer-returning CBLAS stubs.
// Netlib CBLAS supports negative increments for binary vector operations;
// SCAL, ASUM and NRM2 have a neutral result for nonpositive increments.
// A missing provider retains the previously unsupported behavior.
// Unpack parenthesised arguments for the shared backend call.
#define BLAS_ARGS(...) __VA_ARGS__
#define CBLAS_LEVEL1_VOID(name, params, args, inactive, bad) \
void cblas_##name params { \
    if (inactive) return; \
    if (bad) { blas_report_null_error("cblas_" #name, "vector"); return; } \
    if (!DA_TRY(name, BLAS_ARGS args)) fprintf(stderr, "vecLib BLAS: cblas_" #name " requires the OpenBLAS backend\n"); \
} \
void cblas_##name##_newlapack params BLAS_NEWLAPACK_ASM(cblas_##name); \
void cblas_##name##_newlapack params { cblas_##name args; }

#define CBLAS_LEVEL1_VALUE(name, t, params, args, neutral, inactive, bad) \
t cblas_##name params { \
    t result = neutral; \
    if (inactive) return result; \
    if (bad) { blas_report_null_error("cblas_" #name, "vector"); return result; } \
    if (!DA_TRY(name, BLAS_ARGS args, &result)) fprintf(stderr, "vecLib BLAS: cblas_" #name " requires the OpenBLAS backend\n"); \
    return result; \
} \
t cblas_##name##_newlapack params BLAS_NEWLAPACK_ASM(cblas_##name); \
t cblas_##name##_newlapack params { return cblas_##name args; }

#define CBLAS_LEVEL1_REAL(p,t) \
CBLAS_LEVEL1_VOID(p##copy, (int n,const t *x,int incx,t *y,int incy), (n,x,incx,y,incy), (n<=0 || !incx || !incy), (!x || !y)) \
CBLAS_LEVEL1_VOID(p##swap, (int n,t *x,int incx,t *y,int incy), (n,x,incx,y,incy), (n<=0 || !incx || !incy), (!x || !y)) \
CBLAS_LEVEL1_VOID(p##rot, (int n,t *x,int incx,t *y,int incy,t c,t s), (n,x,incx,y,incy,c,s), (n<=0 || !incx || !incy), (!x || !y)) \
CBLAS_LEVEL1_VOID(p##rotg, (t *a,t *b,t *c,t *s), (a,b,c,s), (0), (!a || !b || !c || !s)) \
CBLAS_LEVEL1_VOID(p##scal, (int n,t alpha,t *x,int incx), (n,alpha,x,incx), (n<=0 || incx<=0), (!x)) \
CBLAS_LEVEL1_VALUE(p##asum, t, (int n,const t *x,int incx), (n,x,incx), 0, (n<=0 || incx<=0), (!x)) \
CBLAS_LEVEL1_VALUE(p##nrm2, t, (int n,const t *x,int incx), (n,x,incx), 0, (n<=0 || incx<=0), (!x))
CBLAS_LEVEL1_VOID(saxpy, (int n,float alpha,const float *x,int incx,float *y,int incy), (n,alpha,x,incx,y,incy), (n<=0 || alpha==0 || !incx || !incy), (!x || !y))
CBLAS_LEVEL1_VALUE(sdot, float, (int n,const float *x,int incx,const float *y,int incy), (n,x,incx,y,incy), 0, (n<=0 || !incx || !incy), (!x || !y))
CBLAS_LEVEL1_REAL(s, float)
CBLAS_LEVEL1_REAL(d, double)
// Reuse the same provider/status/alias path for interleaved complex vectors.
#define CBLAS_LEVEL1_COMPLEX(p, real_scale, t) \
CBLAS_LEVEL1_VOID(p##axpy, (int n,const void *alpha,const void *x,int incx,void *y,int incy), (n,alpha,x,incx,y,incy), (n<=0 || !incx || !incy), (!alpha || !x || !y)) \
CBLAS_LEVEL1_VOID(p##copy, (int n,const void *x,int incx,void *y,int incy), (n,x,incx,y,incy), (n<=0 || !incx || !incy), (!x || !y)) \
CBLAS_LEVEL1_VOID(p##swap, (int n,void *x,int incx,void *y,int incy), (n,x,incx,y,incy), (n<=0 || !incx || !incy), (!x || !y)) \
CBLAS_LEVEL1_VOID(p##scal, (int n,const void *alpha,void *x,int incx), (n,alpha,x,incx), (n<=0 || incx<=0), (!alpha || !x)) \
CBLAS_LEVEL1_VOID(real_scale, (int n,t alpha,void *x,int incx), (n,alpha,x,incx), (n<=0 || incx<=0), (!x))
CBLAS_LEVEL1_COMPLEX(c, csscal, float)
CBLAS_LEVEL1_COMPLEX(z, zdscal, double)
#undef CBLAS_LEVEL1_COMPLEX
#define CBLAS_COMPLEX_REAL(name, t) \
CBLAS_LEVEL1_VALUE(name, t, (int n,const void *x,int incx), (n,x,incx), 0, (n<=0 || incx<=0), (!x))
CBLAS_COMPLEX_REAL(scasum, float)
CBLAS_COMPLEX_REAL(scnrm2, float)
CBLAS_COMPLEX_REAL(dzasum, double)
CBLAS_COMPLEX_REAL(dznrm2, double)
#undef CBLAS_COMPLEX_REAL
CBLAS_LEVEL1_VALUE(dsdot, double, (int n,const float *x,int incx,const float *y,int incy), (n,x,incx,y,incy), 0, (n<=0 || !incx || !incy), (!x || !y))
CBLAS_LEVEL1_VALUE(sdsdot, float, (int n,float alpha,const float *x,int incx,const float *y,int incy), (n,alpha,x,incx,y,incy), alpha, (n<=0 || !incx || !incy), (!x || !y))
#undef CBLAS_LEVEL1_REAL
#undef CBLAS_LEVEL1_VALUE
#undef CBLAS_LEVEL1_VOID
#undef BLAS_ARGS

static void daxpy_core(int N, double alpha, const double* X, int incX, double* Y, int incY)
{
	if (N <= 0 || alpha == 0.0 || !incX || !incY)
		return;
	if (!X || !Y) { blas_report_null_error("cblas_daxpy", "vector"); return; }
	if (DA_TRY(daxpy, N, alpha, X, incX, Y, incY)) return;

	const double* x = X + blas_vec_start(N, incX);
	double* y = Y + blas_vec_start(N, incY);

	for (int i = 0; i < N; ++i)
		y[(ptrdiff_t)i * incY] += alpha * x[(ptrdiff_t)i * incX];
}

static double ddot_core(int N, const double* X, int incX, const double* Y, int incY)
{
	double sum = 0.0;

	if (N <= 0 || !incX || !incY)
		return 0.0;
	if (!X || !Y) { blas_report_null_error("cblas_ddot", "vector"); return 0.0; }
	if (DA_TRY(ddot, N, X, incX, Y, incY, &sum)) return sum;

	const double* x = X + blas_vec_start(N, incX);
	const double* y = Y + blas_vec_start(N, incY);

	for (int i = 0; i < N; ++i)
		sum += x[(ptrdiff_t)i * incX] * y[(ptrdiff_t)i * incY];
	return sum;
}

static int dgemm_check(const char* param, int value, int valid)
{
	if (!valid)
		blas_report_param_error("cblas_dgemm", param, value);
	return valid;
}

static void dgemm_core(enum CBLAS_ORDER Order, enum CBLAS_TRANSPOSE TransA, enum CBLAS_TRANSPOSE TransB,
                       int M, int N, int K, double alpha, const double* A, int lda,
                       const double* B, int ldb, double beta, double* C, int ldc)
{
	if (!dgemm_check("Order", (int)Order, blas_valid_order(Order)) ||
	    !dgemm_check("TransA", (int)TransA, blas_valid_trans(TransA)) ||
	    !dgemm_check("TransB", (int)TransB, blas_valid_trans(TransB)) ||
	    !dgemm_check("M", M, M >= 0) || !dgemm_check("N", N, N >= 0) || !dgemm_check("K", K, K >= 0))
		return;

	int row = Order == CblasRowMajor;
	int ta = TransA != CblasNoTrans;
	int tb = TransB != CblasNoTrans;

	if (!dgemm_check("lda", lda, lda >= blas_max1(ta == row ? M : K)) ||
	    !dgemm_check("ldb", ldb, ldb >= blas_max1(tb == row ? K : N)) ||
	    !dgemm_check("ldc", ldc, ldc >= blas_max1(row ? N : M)))
		return;
	if (M == 0 || N == 0 || ((alpha == 0 || K == 0) && beta == 1))
		return;
	if (!C || (alpha != 0 && K && (!A || !B))) {
		blas_report_null_error("cblas_dgemm", "matrix");
		return;
	}
	if (alpha != 0 && K && DA_TRY(dgemm, Order, ta ? CblasTrans : CblasNoTrans,
			tb ? CblasTrans : CblasNoTrans, M, N, K, alpha, A, lda, B, ldb, beta, C, ldc))
		return;

	/* C in row order is its transpose in column order: C' = op(B)' op(A)'. */
	if (row)
	{
		const double* matrix = A;
		int value = lda;
		A = B, lda = ldb, B = matrix, ldb = value;
		value = ta, ta = tb, tb = value;
		value = M, M = N, N = value;
	}

	for (int j = 0; j < N; ++j)
	{
		double* c = C + (ptrdiff_t)j * ldc;

		if (beta == 0.0)
			for (int i = 0; i < M; ++i)
				c[i] = 0.0;
		else if (beta != 1.0)
			for (int i = 0; i < M; ++i)
				c[i] *= beta;
		if (alpha == 0.0 || K == 0)
			continue;

		const double* b = tb ? B + j : B + (ptrdiff_t)j * ldb;
		int incB = tb ? ldb : 1;

		if (ta)
			for (int i = 0; i < M; ++i)
				c[i] += alpha * ddot_core(K, A + (ptrdiff_t)i * lda, 1, b, incB);
		else
			for (int l = 0; l < K; ++l)
			{
				double factor = alpha * b[(ptrdiff_t)l * incB];
				for (int i = 0; i < M; ++i)
					c[i] += factor * A[i + (ptrdiff_t)l * lda];
			}
	}
}

void cblas_daxpy(const int N, const double alpha, const double* X, const int incX, double* Y, const int incY)
{
	daxpy_core(N, alpha, X, incX, Y, incY);
}

void cblas_daxpy_newlapack(const int N, const double alpha, const double* X, const int incX, double* Y, const int incY) BLAS_NEWLAPACK_ASM(cblas_daxpy);

void cblas_daxpy_newlapack(const int N, const double alpha, const double* X, const int incX, double* Y, const int incY)
{
	daxpy_core(N, alpha, X, incX, Y, incY);
}

double cblas_ddot(const int N, const double* X, const int incX, const double* Y, const int incY)
{
	return ddot_core(N, X, incX, Y, incY);
}

double cblas_ddot_newlapack(const int N, const double* X, const int incX, const double* Y, const int incY) BLAS_NEWLAPACK_ASM(cblas_ddot);

double cblas_ddot_newlapack(const int N, const double* X, const int incX, const double* Y, const int incY)
{
	return ddot_core(N, X, incX, Y, incY);
}

void cblas_dgemm(const enum CBLAS_ORDER Order, const enum CBLAS_TRANSPOSE TransA, const enum CBLAS_TRANSPOSE TransB,
                 const int M, const int N, const int K, const double alpha, const double* A, const int lda,
                 const double* B, const int ldb, const double beta, double* C, const int ldc)
{
	dgemm_core(Order, TransA, TransB, M, N, K, alpha, A, lda, B, ldb, beta, C, ldc);
}

void cblas_dgemm_newlapack(const enum CBLAS_ORDER Order, const enum CBLAS_TRANSPOSE TransA, const enum CBLAS_TRANSPOSE TransB,
                 const int M, const int N, const int K, const double alpha, const double* A, const int lda,
                 const double* B, const int ldb, const double beta, double* C, const int ldc) BLAS_NEWLAPACK_ASM(cblas_dgemm);

void cblas_dgemm_newlapack(const enum CBLAS_ORDER Order, const enum CBLAS_TRANSPOSE TransA, const enum CBLAS_TRANSPOSE TransB,
                 const int M, const int N, const int K, const double alpha, const double* A, const int lda,
                 const double* B, const int ldb, const double beta, double* C, const int ldc)
{
	dgemm_core(Order, TransA, TransB, M, N, K, alpha, A, lda, B, ldb, beta, C, ldc);
}
