// SPDX-License-Identifier: GPL-3.0-or-later
// Run exactly the non-fallback host checks through the actual Mach-O-to-ELF
// loader; the public API tests run separately.
#define DARLING_ACCELERATE_BACKENDS 1
#include "../../src/frameworks/Accelerate/accelerate_backend.h"
#define da_sposv(...) DA_TRY(sposv, __VA_ARGS__)
#define da_ssyev(...) DA_TRY(ssyev, __VA_ARGS__)
#define da_dsysv(...) DA_TRY(dsysv, __VA_ARGS__)
#define da_dgesvd(...) DA_TRY(dgesvd, __VA_ARGS__)
#define da_sgemm(...) DA_TRY(sgemm, __VA_ARGS__)
#define da_dgemm(...) DA_TRY(dgemm, __VA_ARGS__)
#define da_dgemv(...) DA_TRY(dgemv, __VA_ARGS__)
#define da_dsyrk(...) DA_TRY(dsyrk, __VA_ARGS__)
#define da_sgemv_precise(...) DA_TRY(sgemv_precise, __VA_ARGS__)
#define da_ssyrk_precise(...) DA_TRY(ssyrk_precise, __VA_ARGS__)
#define da_scale_plane_half(...) DA_TRY(scale_plane_half, __VA_ARGS__)
#define da_fill_argb(...) DA_TRY(fill_argb, __VA_ARGS__)
#define da_permute_argb(...) DA_TRY(permute_argb, __VA_ARGS__)
#define da_saxpy(...) DA_TRY(saxpy, __VA_ARGS__)
#define da_scopy(...) DA_TRY(scopy, __VA_ARGS__)
#define da_sscal(...) DA_TRY(sscal, __VA_ARGS__)
#define da_sdot(...) DA_TRY(sdot, __VA_ARGS__)
#define da_sasum(...) DA_TRY(sasum, __VA_ARGS__)
#define da_snrm2(...) DA_TRY(snrm2, __VA_ARGS__)
#define da_daxpy(...) DA_TRY(daxpy, __VA_ARGS__)
#define da_dcopy(...) DA_TRY(dcopy, __VA_ARGS__)
#define da_dscal(...) DA_TRY(dscal, __VA_ARGS__)
#define da_ddot(...) DA_TRY(ddot, __VA_ARGS__)
#define da_dasum(...) DA_TRY(dasum, __VA_ARGS__)
#define da_dnrm2(...) DA_TRY(dnrm2, __VA_ARGS__)
#define da_dsdot(...) DA_TRY(dsdot, __VA_ARGS__)
#define da_sdsdot(...) DA_TRY(sdsdot, __VA_ARGS__)
#include "backend-test.c"
