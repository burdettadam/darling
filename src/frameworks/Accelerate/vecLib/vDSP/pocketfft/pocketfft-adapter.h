// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_POCKETFFT_ADAPTER_H
#define DARLING_POCKETFFT_ADAPTER_H
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
// Internal to vDSP; not part of the public Accelerate export surface.
#define DA_FFT_API __attribute__((visibility("hidden")))
DA_FFT_API int da_fft_complex(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi);
DA_FFT_API int da_fft_real(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi);
#ifdef __cplusplus
}
#endif
#endif
