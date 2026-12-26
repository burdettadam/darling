/* SPDX-License-Identifier: GPL-3.0-or-later */
#define _GNU_SOURCE
#include "initial_image.h"
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stddef.h>
#include <string.h>
#include <sys/stat.h>

bool mldr_initial_image_from_env(const char* const* environment, int* descriptor,
    bool* present)
{
    const char* value = NULL;
    if (!environment || !descriptor || !present) return false;
    for (size_t index = 0; environment[index]; ++index) {
        if (strncmp(environment[index], MLDR_INITIAL_IMAGE_ENV_PREFIX,
                sizeof(MLDR_INITIAL_IMAGE_ENV_PREFIX) - 1)) continue;
        if (value) return false;
        value = environment[index] + sizeof(MLDR_INITIAL_IMAGE_ENV_PREFIX) - 1;
    }
    if (!value) {
        *descriptor = -1;
        *present = false;
        return true;
    }
    /* Version and canonical decimal encoding are deliberately fixed. */
    if (value[0] != '1' || value[1] != ':' || value[2] < '1' || value[2] > '9')
        return false;
    unsigned result = 0;
    for (size_t index = 2; value[index]; ++index) {
        if (index > 11 || value[index] < '0' || value[index] > '9') return false;
        unsigned digit = (unsigned)(value[index] - '0');
        if (result > ((unsigned)INT_MAX - digit) / 10) return false;
        result = result * 10 + digit;
    }
    if (result < 3) return false;
    *descriptor = (int)result;
    *present = true;
    return true;
}

static int read_only_regular(int descriptor, struct stat* state)
{
    if (descriptor < 0) return -EBADF;
    int flags = fcntl(descriptor, F_GETFL);
    if (flags < 0) return -errno;
    if ((flags & O_ACCMODE) != O_RDONLY || (flags & O_PATH)) return -EINVAL;
    if (fstat(descriptor, state)) return -errno;
    return S_ISREG(state->st_mode) ? 0 : -EINVAL;
}

int mldr_ordinary_image_validate(int descriptor)
{
    struct stat state;
    return read_only_regular(descriptor, &state);
}

int mldr_sealed_image_validate(int descriptor)
{
    struct stat state;
    int error = read_only_regular(descriptor, &state);
    if (error) return error;
    if (state.st_size <= 0 ||
        (unsigned long long)state.st_size > MLDR_SEALED_IMAGE_MAX) return -EINVAL;
    int seals = fcntl(descriptor, F_GET_SEALS);
    if (seals < 0) return -errno;
    const int required = F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL;
    if ((seals & required) != required) return -EPERM;
    return 0;
}

int mldr_initial_image_validate(int descriptor)
{
    if (descriptor < 3) return -EBADF;
    return mldr_sealed_image_validate(descriptor);
}
