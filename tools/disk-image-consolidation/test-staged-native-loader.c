// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise the existing host wrapper lookup using only staged ELF libraries.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <link.h>
#include <limits.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "dlopen_host.h"
#include "PartitionSnapshot.h"

static int require_staged(struct dl_phdr_info *info, size_t size, void *opaque)
{
    (void)size;
    const char *root = opaque;
    const char *name = info->dlpi_name;
    if (!name || !*name || strcmp(name, "linux-vdso.so.1") == 0)
        return 0;
    char actual[PATH_MAX];
    size_t n = strlen(root);
    if (!realpath(name, actual) || strncmp(root, actual, n) ||
            actual[n] != '/' || strchr(actual + n + 1, '/')) {
        fprintf(stderr, "ELF dependency outside staged runtime: %s\n", name);
        return 1;
    }
    return 0;
}

int main(int argc, char **argv)
{
    char root[PATH_MAX], actual[PATH_MAX], expected[PATH_MAX];
    if (argc != 2 || !realpath(argv[1], root))
        return 2;
    int n = snprintf(expected, sizeof(expected), "%s/libdarling-dmg-probe.so", root);
    if (n < 0 || n >= (int)sizeof(expected))
        return 2;
    void *handle = dlopen_host("libdarling-dmg-probe.so");
    if (!handle)
        return 3;
    int (*probe)(const void *, uint64_t, uint32_t, struct dmg_snapshot_partition *,
                 uint32_t, uint32_t *) = dlsym(handle, "darling_dmg_probe_snapshot");
    Dl_info loaded;
    if (!probe || !dladdr((const void *)probe, &loaded) ||
            !realpath(loaded.dli_fname, actual) || strcmp(actual, expected) ||
            dl_iterate_phdr(require_staged, root))
        return 4;
    struct dmg_snapshot_partition row = {.number = 123};
    uint32_t count = 7;
    if (probe(NULL, 0, DMG_SNAPSHOT_GPT, &row, 1, &count) != 1 ||
            count != 0 || row.number != 123) {
        dlclose(handle);
        return 5;
    }
    if (dlclose(handle))
        return 6;
    puts("PASS staged native bridge lookup, dependency confinement and ABI rejection");
    return 0;
}
