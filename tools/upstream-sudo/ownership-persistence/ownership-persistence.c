/* Independent file persistence and copy-up contracts; see README.md. */
#define _POSIX_C_SOURCE 200809L
#define _DARWIN_C_SOURCE 1
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

static unsigned checks, failures;
static const char persistent_bytes[] = "Darling persistent ownership payload.\n";
static const char lower_bytes[] = "Darling copy-up lower payload.\n";
static const char changed_bytes[] = "Darling copy-up modified payload.\n";

static bool check(bool result, const char *description)
{
    ++checks;
    if (!result)
        ++failures;
    printf("%s: %s\n", result ? "PASS" : "FAIL", description);
    return result;
}

static bool identity(const struct stat *status, uid_t uid, gid_t gid, mode_t mode)
{
    bool valid = status->st_uid == uid && status->st_gid == gid &&
        (status->st_mode & 07777) == mode;
    if (!valid)
        printf("Observed ownership/mode %ju:%ju:%04o; expected %ju:%ju:%04o\n",
            (uintmax_t)status->st_uid, (uintmax_t)status->st_gid,
            (unsigned)(status->st_mode & 07777), (uintmax_t)uid,
            (uintmax_t)gid, (unsigned)mode);
    return check(valid, "ownership and mode match the independent expectation");
}

static bool bytes_match(int fd, const char *expected)
{
    char buffer[128];
    size_t used = 0, wanted = strlen(expected);
    ssize_t count = 0;
    if (!check(lseek(fd, 0, SEEK_SET) == 0, "file offset can return to the beginning"))
        return false;
    while (used < sizeof(buffer)) {
        count = read(fd, buffer + used, sizeof(buffer) - used);
        if (count < 0 && errno == EINTR)
            continue;
        if (count <= 0)
            break;
        used += (size_t)count;
    }
    return check(count == 0 && used == wanted && memcmp(buffer, expected, wanted) == 0,
        "file contents and length remain exact");
}

static bool write_bytes(int fd, const char *value)
{
    size_t used = 0, wanted = strlen(value);
    ssize_t count;
    if (!check(ftruncate(fd, 0) == 0 && lseek(fd, 0, SEEK_SET) == 0,
        "the opened file can be replaced through its descriptor"))
        return false;
    while (used < wanted) {
        count = write(fd, value + used, wanted - used);
        if (count < 0 && errno == EINTR)
            continue;
        if (count <= 0)
            break;
        used += (size_t)count;
    }
    return check(used == wanted, "all fixture bytes are written") &&
        check(fsync(fd) == 0, "file data and attributes synchronize successfully");
}

static int directory(const char *path, uid_t uid, gid_t gid, bool prepare)
{
    struct stat status;
    int fd;
    if (prepare && !check(mkdir(path, 0700) == 0, "the private fixture directory is new"))
        return -1;
    fd = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (!check(fd >= 0, "the fixture directory opens without following a link"))
        return -1;
    if (prepare && !check(fchown(fd, (uid_t)-1, gid) == 0 && fchmod(fd, 0700) == 0,
        "the owner selects its own group and private directory mode")) {
        close(fd);
        return -1;
    }
    if (!check(fstat(fd, &status) == 0 && S_ISDIR(status.st_mode),
        "the fixture object is a directory") || !identity(&status, uid, gid, 0700)) {
        close(fd);
        return -1;
    }
    return fd;
}

static void persistence(const char *path, uid_t uid, gid_t gid, bool prepare)
{
    int dir = directory(path, uid, gid, prepare), fd, denied;
    struct stat current, alias;
    if (dir < 0)
        return;
    if (prepare) {
        fd = openat(dir, "created", O_CREAT | O_EXCL | O_RDWR | O_NOFOLLOW | O_CLOEXEC, 0600);
        if (check(fd >= 0, "a new persistent file is created exclusively")) {
            write_bytes(fd, persistent_bytes);
            check(fchown(fd, (uid_t)-1, gid) == 0 && fchmod(fd, 0440) == 0,
                "the ordinary owner selects a readable, nonwritable file mode");
            check(linkat(dir, "created", dir, "alias", 0) == 0,
                "the persistent object receives a hard-link alias");
            check(renameat(dir, "created", dir, "renamed") == 0,
                "the original name moves while the alias remains");
            check(fsync(fd) == 0, "final file attributes synchronize before shutdown");
            check(close(fd) == 0, "the prepared file descriptor closes");
        }
    }
    fd = openat(dir, "renamed", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (check(fd >= 0, "the renamed persistent file is readable")) {
        if (check(fstat(fd, &current) == 0 && S_ISREG(current.st_mode),
            "the persistent object is a regular file")) {
            identity(&current, uid, gid, 0440);
            check(current.st_nlink == 2, "both persistent hard links are retained");
            if (check(fstatat(dir, "alias", &alias, AT_SYMLINK_NOFOLLOW) == 0,
                "the persistent alias is present"))
                check(S_ISREG(alias.st_mode) && current.st_dev == alias.st_dev &&
                    current.st_ino == alias.st_ino && current.st_uid == alias.st_uid &&
                    current.st_gid == alias.st_gid && current.st_mode == alias.st_mode &&
                    current.st_size == alias.st_size,
                    "the two persistent names still identify one object");
        }
        bytes_match(fd, persistent_bytes);
        check(close(fd) == 0, "the verification descriptor closes");
    }
    errno = 0;
    check(fstatat(dir, "created", &current, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT,
        "the old name remains absent after rename");
    errno = 0;
    denied = openat(dir, "renamed", O_WRONLY | O_NOFOLLOW | O_CLOEXEC);
    check(denied == -1 && errno == EACCES,
        "a new writable open obeys the persisted read-only mode");
    if (denied >= 0)
        close(denied);
    check(close(dir) == 0, "the fixture directory descriptor closes");
}

static void copy_up(const char *path, uid_t uid, gid_t gid, bool prepare)
{
    int fd;
    struct stat status;
    if (!check(lstat(path, &status) == 0 && S_ISREG(status.st_mode),
        "the selected copy-up object is a regular file") || !identity(&status, uid, gid, 0666))
        return;
    fd = open(path, (prepare ? O_RDWR : O_RDONLY) | O_NOFOLLOW | O_CLOEXEC);
    if (!check(fd >= 0, "the public fixture opens through its ordinary guest pathname"))
        return;
    if (check(fstat(fd, &status) == 0 && S_ISREG(status.st_mode),
        "the opened copy-up object remains a regular file"))
        identity(&status, uid, gid, 0666);
    if (prepare) {
        if (bytes_match(fd, lower_bytes))
            write_bytes(fd, changed_bytes);
        if (check(fstat(fd, &status) == 0, "metadata is readable after copy-up"))
            identity(&status, uid, gid, 0666);
    }
    bytes_match(fd, changed_bytes);
    check(close(fd) == 0, "the copy-up descriptor closes");
}

static bool number(const char *value, uintmax_t *result)
{
    char *end;
    unsigned long parsed;
    if (!*value || strspn(value, "0123456789") != strlen(value))
        return false;
    errno = 0;
    parsed = strtoul(value, &end, 10);
    if (errno || *end || parsed >= UINT32_MAX)
        return false;
    *result = parsed;
    return true;
}

int main(int argc, char **argv)
{
    uintmax_t uid, gid, lower_uid, lower_gid;
    bool prepare;
    if (argc != 9 || (strcmp(argv[1], "prepare") && strcmp(argv[1], "verify")) ||
        (strcmp(argv[2], "persistence") && strcmp(argv[2], "copy-up")) ||
        argv[3][0] != '/' || argv[4][0] != '/' ||
        !number(argv[5], &uid) || !number(argv[6], &gid) ||
        !number(argv[7], &lower_uid) || !number(argv[8], &lower_gid) || !uid || !gid) {
        fprintf(stderr, "FAIL: expected prepare|verify persistence|copy-up ROOT LOWER UID GID LOWER_UID LOWER_GID\n");
        return 2;
    }
    prepare = !strcmp(argv[1], "prepare");
    if (check(getuid() == (uid_t)uid && geteuid() == (uid_t)uid &&
        getgid() == (gid_t)gid && getegid() == (gid_t)gid,
        "the fixture is an ordinary guest process with the expected real/effective IDs")) {
        if (!strcmp(argv[2], "persistence"))
            persistence(argv[3], (uid_t)uid, (gid_t)gid, prepare);
        else
            copy_up(argv[4], (uid_t)lower_uid, (gid_t)lower_gid, prepare);
    }
    printf("OWNERSHIP_PERSISTENCE_RESULT case=%s phase=%s checks=%u failures=%u\n",
        argv[2], argv[1], checks, failures);
    return failures ? 1 : 0;
}
