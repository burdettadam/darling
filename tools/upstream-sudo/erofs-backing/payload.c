/* Inert native fixture: success requires ordinary IDs and no inherited backing FDs.
 * This is part of Darling's standalone investigation tooling, not a guest program.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <stdlib.h>
#include <sys/types.h>
#include <unistd.h>

int main(void)
{
    uid_t real_uid, effective_uid, saved_uid;
    gid_t real_gid, effective_gid, saved_gid;
    if (getresuid(&real_uid, &effective_uid, &saved_uid) ||
        getresgid(&real_gid, &effective_gid, &saved_gid) ||
        !real_uid || real_uid != effective_uid || real_uid != saved_uid ||
        !real_gid || real_gid != effective_gid || real_gid != saved_gid)
        return 71;
    DIR *directory = opendir("/proc/self/fd");
    if (!directory)
        return 72;
    const int own_descriptor = dirfd(directory);
    struct dirent *entry;
    errno = 0;
    while ((entry = readdir(directory))) {
        char *end = NULL;
        long descriptor = strtol(entry->d_name, &end, 10);
        if (end == entry->d_name || *end)
            continue;
        if (descriptor > 2 && descriptor != own_descriptor) {
            closedir(directory);
            return 73;
        }
    }
    int error = errno;
    if (closedir(directory) || error)
        return 74;
    static const char message[] = "darling-erofs-native-exec-ok\n";
    return write(STDOUT_FILENO, message, sizeof(message) - 1) == sizeof(message) - 1 ? 0 : 75;
}
