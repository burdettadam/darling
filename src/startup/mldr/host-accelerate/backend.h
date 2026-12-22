// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_ACCELERATE_BACKEND_H
#define DARLING_ACCELERATE_BACKEND_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
// Return 1 only when the backend executed. Return 0 without changing caller
// buffers if unsupported or unavailable. No host allocations cross this ABI.
#define DA_API __attribute__((visibility("default")))
DA_API int da_sposv(char uplo, int n, int nrhs, float *a, int lda,
    float *b, int ldb, int *info);
DA_API int da_ssyev(char job, char uplo, int n, float *a, int lda,
    float *w, float *work, int lwork, int *info);
DA_API int da_dsysv(char uplo, int n, int nrhs, double *a, int lda,
    int *ipiv, double *b, int ldb, double *work, int lwork, int *info);
DA_API int da_dgesvd(char ju, char jv, int m, int n, double *a, int lda,
    double *s, double *u, int ldu, double *vt, int ldvt, double *work, int lwork, int *info);
DA_API int da_sgemm(int order, int ta, int tb, int m, int n, int k,
    float alpha, const float *a, int lda, const float *b, int ldb, float beta, float *c, int ldc);
DA_API int da_dgemm(int order, int ta, int tb, int m, int n, int k,
    double alpha, const double *a, int lda, const double *b, int ldb, double beta, double *c, int ldc);
DA_API int da_dgemv(int order, int trans, int m, int n, double alpha,
    const double *a, int lda, const double *x, int incx, double beta, double *y, int incy);
DA_API int da_dsyrk(int order, int uplo, int trans, int n, int k, double alpha,
    const double *a, int lda, double beta, double *c, int ldc);
DA_API int da_sgemv_precise(int order, int trans, int m, int n, float alpha,
    const float *a, int lda, const float *x, int incx, float beta, float *y, int incy);
DA_API int da_ssyrk_precise(int order, int uplo, int trans, int n, int k, float alpha,
    const float *a, int lda, float beta, float *c, int ldc);
// Level 1 BLAS: status is separate from scalar results.
DA_API int da_saxpy(int n, float alpha, const float *x, int incx, float *y, int incy);
DA_API int da_scopy(int n, const float *x, int incx, float *y, int incy);
DA_API int da_sswap(int n, float *x, int incx, float *y, int incy);
DA_API int da_srot(int n, float *x, int incx, float *y, int incy, float c, float s);
DA_API int da_srotg(float *a, float *b, float *c, float *s);
DA_API int da_sscal(int n, float alpha, float *x, int incx);
DA_API int da_sdot(int n, const float *x, int incx, const float *y, int incy, float *result);
DA_API int da_sasum(int n, const float *x, int incx, float *result);
DA_API int da_snrm2(int n, const float *x, int incx, float *result);
DA_API int da_daxpy(int n, double alpha, const double *x, int incx, double *y, int incy);
DA_API int da_dcopy(int n, const double *x, int incx, double *y, int incy);
DA_API int da_dswap(int n, double *x, int incx, double *y, int incy);
DA_API int da_drot(int n, double *x, int incx, double *y, int incy, double c, double s);
DA_API int da_drotg(double *a, double *b, double *c, double *s);
DA_API int da_dscal(int n, double alpha, double *x, int incx);
DA_API int da_ddot(int n, const double *x, int incx, const double *y, int incy, double *result);
DA_API int da_dasum(int n, const double *x, int incx, double *result);
DA_API int da_dnrm2(int n, const double *x, int incx, double *result);
DA_API int da_dsdot(int n, const float *x, int incx, const float *y, int incy, double *result);
DA_API int da_sdsdot(int n, float alpha, const float *x, int incx, const float *y, int incy, float *result);
// Complex CBLAS uses opaque pointers to interleaved real/imaginary elements.
DA_API int da_caxpy(int n, const void *alpha, const void *x, int incx, void *y, int incy);
DA_API int da_ccopy(int n, const void *x, int incx, void *y, int incy);
DA_API int da_cscal(int n, const void *alpha, void *x, int incx);
DA_API int da_csscal(int n, float alpha, void *x, int incx);
DA_API int da_cswap(int n, void *x, int incx, void *y, int incy);
DA_API int da_dzasum(int n, const void *x, int incx, double *result);
DA_API int da_dznrm2(int n, const void *x, int incx, double *result);
DA_API int da_scasum(int n, const void *x, int incx, float *result);
DA_API int da_scnrm2(int n, const void *x, int incx, float *result);
DA_API int da_zaxpy(int n, const void *alpha, const void *x, int incx, void *y, int incy);
DA_API int da_zcopy(int n, const void *x, int incx, void *y, int incy);
DA_API int da_zdscal(int n, double alpha, void *x, int incx);
DA_API int da_zscal(int n, const void *alpha, void *x, int incx);
DA_API int da_zswap(int n, void *x, int incx, void *y, int incy);
DA_API int da_scale_plane_half(const uint8_t *src, int src_stride,
    uint8_t *dst, int dst_stride, int dst_width, int dst_height);
DA_API int da_fill_argb(uint8_t *dst, int stride, int width, int height, const uint8_t color[4]);
DA_API int da_permute_argb(const uint8_t *src, int src_stride, uint8_t *dst, int dst_stride,
    int width, int height, const uint8_t map[4]);
#ifdef __cplusplus
}
#endif
#endif
