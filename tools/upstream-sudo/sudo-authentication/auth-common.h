#ifndef DARLING_SUDO_AUTH_COMMON_H
#define DARLING_SUDO_AUTH_COMMON_H

#include "../contracts/contract-ids.h"
#include <fcntl.h>
#include <stdbool.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utmpx.h>

static unsigned auth_checks, auth_failures;

static inline void auth_check(bool passed, const char *description)
{
    ++auth_checks;
    if (!passed)
        ++auth_failures;
    printf("%s: %s\n", passed ? "PASS" : "FAIL", description);
}

static inline void auth_erase(void *memory, size_t length)
{
    volatile unsigned char *bytes = memory;
    while (length--)
        *bytes++ = 0;
}

/* Private disposable fixtures only; never print their bytes. */
static inline bool auth_read_secret(const char *path, char output[513])
{
    struct stat metadata;
    size_t used = 0;
    int descriptor = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    bool valid = false;
    memset(output, 0, 513);
    if (descriptor < 0)
        return false;
    if (fstat(descriptor, &metadata) != 0 || !S_ISREG(metadata.st_mode) ||
        (metadata.st_mode & 0077) != 0)
        goto finish;
    while (used < 513) {
        ssize_t count = read(descriptor, output + used, 513 - used);
        if (count < 0 && errno == EINTR)
            continue;
        if (count < 0)
            goto finish;
        if (count == 0)
            break;
        used += (size_t)count;
    }
    if (used == 513)
        goto finish;
    if (used && output[used - 1] == '\n')
        output[--used] = 0;
    valid = used > 0 && used < 512 && memchr(output, 0, used) == NULL &&
        memchr(output, '\n', used) == NULL && memchr(output, '\r', used) == NULL;
finish:
    if (close(descriptor) != 0)
        valid = false;
    if (!valid)
        auth_erase(output, 513);
    return valid;
}

static inline bool auth_accounting(const char *terminal, struct utmpx *copy)
{
    struct utmpx query = {0}, *entry;
    bool found;
    if (strlen(terminal) >= sizeof(query.ut_line))
        return false;
    memcpy(query.ut_line, terminal, strlen(terminal) + 1);
    setutxent();
    entry = getutxline(&query);
    found = entry != NULL;
    if (found)
        *copy = *entry;
    endutxent();
    return found;
}

static inline bool auth_dead_accounting(const struct utmpx *opened)
{
    struct utmpx *entry;
    bool found = false;
    setutxent();
    while ((entry = getutxent()) != NULL) {
        if (entry->ut_type == DEAD_PROCESS && entry->ut_pid == opened->ut_pid &&
            memcmp(entry->ut_id, opened->ut_id, sizeof(entry->ut_id)) == 0) {
            found = true;
            break;
        }
    }
    endutxent();
    return found;
}

static inline bool auth_root_session(const struct utmpx *entry, pid_t process)
{
    return entry->ut_type == USER_PROCESS && entry->ut_pid == process &&
        strncmp(entry->ut_user, "root", sizeof(entry->ut_user)) == 0;
}

#endif
