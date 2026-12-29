// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include_next <stuff/breakout.h>

// cctools 1035 added deterministic_libraries before throttle. Match the
// current non-archiver tools (bitcode_strip, codesign_allocate, ctf_insert).
#define writeout(archs, count, output, mode, sort, commons, wide, warnings, throttle) \
    writeout(archs, count, output, mode, sort, commons, wide, warnings, FALSE, throttle)
