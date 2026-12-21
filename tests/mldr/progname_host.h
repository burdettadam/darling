/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Test-only declarations shared by the pinned name units and the parser. */
#pragma once
#include <stddef.h>

/* Values from the target sys/param.h and sys/sysctl.h. */
#define MAXCOMLEN 16
#define CTL_KERN 1
#define KERN_PROCNAME 62

char **_NSGetProgname(void);
int mldr_test_program_vars(int *, char ***);
const char *sudo_getprogname(void);
void sudo_setprogname(const char *);
int mldr_test_name_sysctl(int *, unsigned int, void *, size_t *, void *, size_t);
size_t sudo_strlcpy(char *, const char *, size_t);
