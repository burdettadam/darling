// Run a real, restricted app container through liblxc rather than qualifying
// mere configuration parsing. The harness is explicit, non-production.
#define _GNU_SOURCE
#include <lxc/lxccontainer.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    if (argc != 4) return 1;
    char *end = NULL;
    unsigned long base = strtoul(argv[3], &end, 10);
    if (!end || *end || base < 65536 || base > 2000000000UL) return 1;
    char uidmap[64], gidmap[64];
    snprintf(uidmap, sizeof(uidmap), "u 0 %lu 65536", base);
    snprintf(gidmap, sizeof(gidmap), "g 0 %lu 65536", base);
    struct lxc_container *container = lxc_container_new("darling-native-probe", argv[1]);
    if (!container) return 1;
    char *rootfs = NULL;
    int result = 1;
    if (asprintf(&rootfs, "dir:%s", argv[2]) < 0) goto done;
    // Deliberately do not disable AppArmor, seccomp or other host policies.
    container->clear_config(container);
    const struct { const char *key, *value; } config[] = {
        {"lxc.rootfs.path", rootfs},
        {"lxc.idmap", uidmap},
        {"lxc.idmap", gidmap},
        {"lxc.net.0.type", "empty"},
        {"lxc.mount.auto", "proc:mixed"},
        {"lxc.uts.name", "darling-native-probe"},
        {"lxc.tty.max", "0"},
        {"lxc.pty.max", "0"},
        {"lxc.log.level", "WARN"},
        {"lxc.log.file", "/dev/stderr"}
    };
    for (size_t i = 0; i < sizeof(config)/sizeof(config[0]); ++i) {
        if (!container->set_config_item(container, config[i].key, config[i].value)) {
            fprintf(stderr, "FAIL: liblxc rejected %s\n", config[i].key);
            goto done;
        }
    }
    if (!container->want_daemonize(container, false)) goto done;
    char *const command[] = {"/probe", argv[3], NULL};
    if (!container->start(container, 0, command)) {
        fprintf(stderr, "FAIL: liblxc app container start\n");
        goto done;
    }
    result = 0;
done:
    free(rootfs);
    lxc_container_put(container);
    return result;
}
