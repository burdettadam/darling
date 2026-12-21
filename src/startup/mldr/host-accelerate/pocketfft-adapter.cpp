// SPDX-License-Identifier: GPL-3.0-or-later
// One implementation for the host qualification library and guest vDSP.
#if !defined(DARLING_ACCELERATE_DIRECT_POCKETFFT) || defined(__x86_64__)
#include "pocketfft-adapter.h"
#define POCKETFFT_NO_MULTITHREADING
#define POCKETFFT_USE_POSIX_MEMALIGN
#include "vendor/pocketfft_hdronly.h"
#include <complex>
#include <limits>
#include <vector>

namespace {
bool fft_valid(size_t n, ptrdiff_t stride, const float *ir, const float *ii, float *or_, float *oi) {
    return n && stride && ir && ii && or_ && oi &&
        stride != std::numeric_limits<ptrdiff_t>::min() &&
        n - 1 <= size_t(std::numeric_limits<ptrdiff_t>::max() / (stride < 0 ? -stride : stride));
}
}
int da_fft_complex(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi) {
    if (!fft_valid(n, stride, ir, ii, or_, oi)) return 0;
    try {
        std::vector<std::complex<float>> values(n);
        for (size_t i = 0; i < n; ++i) {
            const ptrdiff_t j = ptrdiff_t(i) * stride;
            values[i] = {ir[j], ii[j]};
        }
        pocketfft::c2c({n}, {sizeof(values[0])}, {sizeof(values[0])}, {0},
            forward != 0, values.data(), values.data(), 1.0f);
        for (size_t i = 0; i < n; ++i) {
            const ptrdiff_t j = ptrdiff_t(i) * stride;
            or_[j] = values[i].real(); oi[j] = values[i].imag();
        }
        return 1;
    } catch (...) { return 0; }
}
int da_fft_real(size_t n, ptrdiff_t stride, int forward,
    const float *ir, const float *ii, float *or_, float *oi) {
    if (n < 2 || n % 2 || !fft_valid(n / 2, stride, ir, ii, or_, oi)) return 0;
    try {
        // vDSP uses even/odd time samples, DC/Nyquist packed into slot 0,
        // and twice the mathematical spectrum for forward real transforms.
        const size_t half = n / 2;
        std::vector<float> time(n);
        std::vector<std::complex<float>> freq(half + 1);
        if (forward) {
            for (size_t j = 0; j < half; ++j) {
                const ptrdiff_t i = ptrdiff_t(j) * stride;
                time[2*j] = ir[i]; time[2*j+1] = ii[i];
            }
            pocketfft::r2c({n}, {sizeof(float)}, {sizeof(freq[0])}, 0, true,
                time.data(), freq.data(), 2.0f);
            or_[0] = freq[0].real(); oi[0] = freq[half].real();
            for (size_t j = 1; j < half; ++j) {
                const ptrdiff_t i = ptrdiff_t(j) * stride;
                or_[i] = freq[j].real(); oi[i] = freq[j].imag();
            }
        } else {
            freq[0] = {ir[0], 0}; freq[half] = {ii[0], 0};
            for (size_t j = 1; j < half; ++j) {
                const ptrdiff_t i = ptrdiff_t(j) * stride;
                freq[j] = {ir[i], ii[i]};
            }
            pocketfft::c2r({n}, {sizeof(freq[0])}, {sizeof(float)}, 0, false,
                freq.data(), time.data(), 1.0f);
            for (size_t j = 0; j < half; ++j) {
                const ptrdiff_t i = ptrdiff_t(j) * stride;
                or_[i] = time[2*j]; oi[i] = time[2*j+1];
            }
        }
        return 1;
    } catch (...) { return 0; }
}
#endif
