/* Use the SDK's legacy declarations and symbol selection, without copying
 * the layout or calling a private kernel test entry point. */
#define _DARWIN_NO_64_BIT_INODE
#include <sys/stat.h>
#include <errno.h>
#include "legacy-stat.h"

_Static_assert(sizeof(((struct stat *)0)->st_ino) == 4, "legacy stat ABI required");

int legacy_stat_matches(const char *path, int fd, dev_t device, uid_t owner,
                        gid_t group, mode_t mode, nlink_t links, off_t size)
{
    struct stat named, opened;
    if (stat(path, &named) || fstat(fd, &opened))
        return 0;
    if (named.st_ino != opened.st_ino || named.st_dev != device || opened.st_dev != device ||
            named.st_uid != owner || opened.st_uid != owner ||
            named.st_gid != group || opened.st_gid != group ||
            named.st_mode != mode || opened.st_mode != mode ||
            named.st_nlink != links || opened.st_nlink != links ||
            named.st_size != size || opened.st_size != size) {
        errno = EIO;
        return 0;
    }
    return 1;
}
