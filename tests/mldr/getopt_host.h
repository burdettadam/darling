/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Linux host declarations for the two standalone Darling libc option units. */
#include <sys/cdefs.h>
#include <err.h>
#include <getopt.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#ifndef __FBSDID
#define __FBSDID(s)
#endif
#ifndef __RCSID
#define __RCSID(s)
#endif

extern int optreset;
extern char *program_invocation_short_name;
static inline const char *_getprogname(void) {
    return program_invocation_short_name;
}
