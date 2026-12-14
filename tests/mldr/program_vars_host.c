/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Use the pinned dynamic libc unit's own ProgramVars layout and accessors. */
#include "crt_externs.c"

/* sudo's env_hooks.o imports this slot as environ in the host fixture. */
extern char **mldr_test_guest_env;

int mldr_test_program_vars(int *argc, char ***argv) {
    static char *name;
    static struct ProgramVars vars;
    /* The host fixture has no Mach-O main executable header. */
    vars = (struct ProgramVars){0, argc, argv, &mldr_test_guest_env, &name};
    _program_vars_init(&vars);
    return _NSGetArgc() == argc && _NSGetArgv() == argv &&
        _NSGetProgname() == &name && _NSGetEnviron() == &mldr_test_guest_env &&
        *_NSGetEnviron() == *_NSGetArgv() + *_NSGetArgc() + 1;
}
