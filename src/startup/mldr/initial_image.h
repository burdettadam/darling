/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef MLDR_INITIAL_IMAGE_H
#define MLDR_INITIAL_IMAGE_H

#include <stdbool.h>

/* A first-launch source, never an exec-attempt identity or a filesystem lease.
 * The caller owns one read-only, fully sealed native regular descriptor and
 * transfers it across native exec. The loader retains it through pre-checkin
 * retries, closes it after loading, and removes this carrier from guest envp.
 * This bounded contract requires observed signing enforcement before mapping.
 */
#define MLDR_INITIAL_IMAGE_ENV_NAME "__mldr_initial_image"
#define MLDR_INITIAL_IMAGE_ENV_PREFIX MLDR_INITIAL_IMAGE_ENV_NAME "="
#define MLDR_INITIAL_IMAGE_MAX (64UL * 1024UL * 1024UL)

#ifdef __cplusplus
extern "C" {
#endif
bool mldr_initial_image_from_env(const char* const* environment, int* descriptor,
    bool* present);
int mldr_initial_image_validate(int descriptor);
#ifdef __cplusplus
}
#endif

#endif
