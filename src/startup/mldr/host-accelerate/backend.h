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
DA_API int da_fft_complex(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi);
DA_API int da_fft_real(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi);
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
DA_API int da_scale_plane_half(const uint8_t *src, int src_stride,
    uint8_t *dst, int dst_stride, int dst_width, int dst_height);
DA_API int da_fill_argb(uint8_t *dst, int stride, int width, int height, const uint8_t color[4]);
DA_API int da_permute_argb(const uint8_t *src, int src_stride, uint8_t *dst, int dst_stride,
    int width, int height, const uint8_t map[4]);
#ifdef __cplusplus
}
#endif
#endif
