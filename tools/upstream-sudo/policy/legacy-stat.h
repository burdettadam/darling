#pragma once

#include <sys/types.h>

/* Pass only ABI-independent fields between the two SDK layouts. */
int legacy_stat_matches(const char *path, int fd, dev_t device, uid_t owner,
                        gid_t group, mode_t mode, nlink_t links, off_t size);
