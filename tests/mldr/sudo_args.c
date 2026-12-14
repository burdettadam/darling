/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Parser fixture for host execution and Darwin link checks. Never link sudo main. */
#include <config.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sudo.h>

#ifdef MLDR_DARLING_PROGNAME
#include <errno.h>
#include "progname_host.h"

static char *guest_name;
char **_NSGetProgname(void) {
    return &guest_name;
}

/* The selected Darling kernel table has no KERN_PROCNAME entry. */
int mldr_test_name_sysctl(int *mib, unsigned int count, void *old, size_t *oldlen,
    void *value, size_t length) {
    (void)oldlen;
    if (count != 2 || mib[0] != CTL_KERN || mib[1] != KERN_PROCNAME ||
        old || !value || length > MAXCOMLEN * 2)
        abort();
    errno = ENOENT;
    return -1;
}
#elif !defined(MLDR_TARGET_SUDO_ARGS)
/* Start empty so initprogname2 takes its normal argv[0] basename fallback. */
const char *mldr_test_progname = "";
#endif

/* No interface enumeration, tracing or shell/edit rewrites in these cases. */
int get_net_ifs(char **addresses) { *addresses = NULL; return 0; }
bool exec_ptrace_intercept_supported(void) { return false; }
bool exec_ptrace_subcmds_supported(void) { return false; }
bool gc_add(enum sudo_gc_types type, void *value) {
    (void)type;
    (void)value;
    abort();
}

#ifdef MLDR_TARGET_SUDO_ARGS
int main(int argc, char **argv) {
#else
int check_sudo_args(int argc, char **argv) {
#endif
    const char *const names[] = {"sudo", "sudoedit", NULL};
    const char *list_user = NULL;
    struct sudo_settings *settings;
    char **args, **extra;
    int offset, count;
    if (argc < 2 || !argv[0] || argv[argc])
        return 1;
#ifdef MLDR_DARLING_PROGNAME
    /* Model a populated guest libc slot before sudo normalizes the name. */
    setprogname(argv[0]);
    const char *slash = strrchr(argv[0], '/');
    const char *program_name = getprogname();
    if (!program_name || strcmp(program_name, slash ? slash + 1 : argv[0]))
        return 5;
#endif
    initprogname2(argv[0], names);
    unsigned int mode = parse_args(argc, argv, "/bin/sh", &offset, &count,
        &args, &settings, &extra, &list_user);
    if (mode != MODE_VERSION && mode != MODE_RUN && mode != (MODE_RUN | MODE_NONINTERACTIVE))
        return 2;
    if (offset < 1 || offset > argc || count != argc - offset ||
        args != argv + offset || args[count] || list_user)
        return 3;
    const char *program = NULL, *directory = NULL;
    for (size_t i = 0; settings[i].name; i++) {
        if (!strcmp(settings[i].name, "progname"))
            program = settings[i].value;
        if (!strcmp(settings[i].name, "cmnd_cwd"))
            directory = settings[i].value;
    }
    if (!program)
        return 4;
    /* NULs preserve whitespace and distinguish empty arguments. */
    printf("%s%c", program, 0);
    printf("%s%c%d%c", mode == MODE_VERSION ? "version" :
        mode == MODE_RUN ? "run" : "noninteractive", 0, offset, 0);
    printf("%s%c", directory ? directory : "", 0);
    for (int i = 0; i < count; i++)
        printf("%s%c", args[i], 0);
    for (size_t i = 0; extra && extra[i]; i++) {
        printf("%s%c", extra[i], 0);
        /* Assignments borrow argv entries. Named environment lookups allocate pairs. */
        int j = 1;
        while (j < offset && argv[j] != extra[i])
            j++;
        if (j == offset)
            free(extra[i]);
    }
    free(extra);
    return 0;
}
