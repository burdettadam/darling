#ifndef DARLING_INSTALLED_GROUPS_H
#define DARLING_INSTALLED_GROUPS_H

#include <sys/types.h>

/* Read the installed process access list through the strict POSIX getgroups
 * interface. Compile the implementation separately from Darwin-extension
 * callers; directory group discovery is not a process credential snapshot. */
int darling_installed_groups(int capacity, gid_t *groups);

#endif
