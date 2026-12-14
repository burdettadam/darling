/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Linux host declarations for Darling libc option and program name units. */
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
/* The host libc name may point inside an argument after loader relocation. */
extern const char *sudo_getprogname(void);
#define _getprogname sudo_getprogname
