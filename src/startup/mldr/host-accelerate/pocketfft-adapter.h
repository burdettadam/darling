// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_POCKETFFT_ADAPTER_H
#define DARLING_POCKETFFT_ADAPTER_H
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
// Guest linkage is private; the native qualification library exports the C ABI.
#ifdef DARLING_ACCELERATE_DIRECT_POCKETFFT
#define DA_FFT_API __attribute__((visibility("hidden")))
#else
#define DA_FFT_API __attribute__((visibility("default")))
#endif
DA_FFT_API int da_fft_complex(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi);
DA_FFT_API int da_fft_real(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi);
#ifdef __cplusplus
}
#endif
#endif
