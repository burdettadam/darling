#ifndef DARLING_PRIVILEGE_CONTRACT_IDS_H
#define DARLING_PRIVILEGE_CONTRACT_IDS_H

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

/* IDs are test inputs; reject a sign, whitespace, overflow and the -1 sentinel. */
static uint32_t id_argument(const char *value)
{
    const char *p;
    char *end;
    uintmax_t id;

    if (!value[0])
        goto invalid;
    for (p = value; *p; ++p) {
        if (*p < '0' || *p > '9')
            goto invalid;
    }
    errno = 0;
    id = strtoumax(value, &end, 10);
    if (errno || *end || id >= UINT32_MAX)
        goto invalid;
    return (uint32_t)id;

invalid:
    fprintf(stderr, "FAIL: invalid numeric identity: %s\n", value);
    exit(2);
}

#endif
