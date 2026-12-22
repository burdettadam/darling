// SPDX-License-Identifier: GPL-3.0-or-later
// Run exactly the non-fallback host checks through the actual Mach-O-to-ELF
// loader; the public API tests run separately.
#define DARLING_ACCELERATE_BACKENDS 1
#include "../../src/frameworks/Accelerate/accelerate_backend.h"
// All backend-test.c calls use the dynamic bridge, including future additions.
#define DA_TEST_CALL(name, ...) DA_TRY(name, __VA_ARGS__)
#include "backend-test.c"
