// SPDX-License-Identifier: GPL-3.0-or-later
// Run exactly the non-fallback host checks through the actual Mach-O-to-ELF
// loader; the public API tests run separately.
#define DARLING_ACCELERATE_BACKENDS 1
#include "../../src/frameworks/Accelerate/accelerate_backend.h"
#define da_fft_complex(...) DA_TRY(fft_complex, __VA_ARGS__)
#define da_fft_real(...) DA_TRY(fft_real, __VA_ARGS__)
#define da_sposv(...) DA_TRY(sposv, __VA_ARGS__)
#define da_ssyev(...) DA_TRY(ssyev, __VA_ARGS__)
#define da_dsysv(...) DA_TRY(dsysv, __VA_ARGS__)
#define da_dgesvd(...) DA_TRY(dgesvd, __VA_ARGS__)
#define da_sgemm(...) DA_TRY(sgemm, __VA_ARGS__)
#define da_dgemm(...) DA_TRY(dgemm, __VA_ARGS__)
#define da_fill_argb(...) DA_TRY(fill_argb, __VA_ARGS__)
#define da_permute_argb(...) DA_TRY(permute_argb, __VA_ARGS__)
#include "backend-test.c"
