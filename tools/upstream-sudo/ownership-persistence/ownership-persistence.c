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

static void report_object(const char *label, const char *view, const struct stat *status)
{
    printf("COPY_UP_OBJECT %s %s dev=%ju ino=%ju uid=%ju gid=%ju mode=%04o\n",
        label, view, (uintmax_t)status->st_dev, (uintmax_t)status->st_ino,
        (uintmax_t)status->st_uid, (uintmax_t)status->st_gid,
        (unsigned)(status->st_mode & 07777));
}

/* Only inspect a failed regular-file precondition. Never retry a writable open
 * or let a second observation replace the original assertion. */
static bool lower_identity(int dir, const char *path, const char *label,
    const struct stat *status, uid_t uid, gid_t gid)
{
    struct stat opened;
    int fd;
    if (identity(status, uid, gid, 0666))
        return true;
    report_object(label, "path", status);
    fd = openat(dir, path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK | O_NOCTTY);
    if (fd < 0) {
        printf("COPY_UP_OBJECT %s openat errno=%d\n", label, errno);
        return false;
    }
    if (fstat(fd, &opened) == 0)
        report_object(label, "fd", &opened);
    else
        printf("COPY_UP_OBJECT %s fstat errno=%d\n", label, errno);
    if (close(fd) < 0)
        printf("COPY_UP_OBJECT %s close errno=%d\n", label, errno);
    return false;
}

static void copy_up(const char *path, uid_t uid, gid_t gid, bool prepare)
{
    int fd;
    struct stat status;
    if (!check(lstat(path, &status) == 0 && S_ISREG(status.st_mode),
        "the selected copy-up object is a regular file") ||
        !lower_identity(AT_FDCWD, path, "single", &status, uid, gid))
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

static bool linked_pair(int dir, const char *second, uid_t uid, gid_t gid)
{
    struct stat source, alias;
    bool valid = true;
    if (!check(fstatat(dir, "source", &source, AT_SYMLINK_NOFOLLOW) == 0 &&
        S_ISREG(source.st_mode), "the first copy-up name is a regular file"))
        return false;
    valid = lower_identity(dir, "source", "source", &source, uid, gid) && valid;
    if (!check(fstatat(dir, second, &alias, AT_SYMLINK_NOFOLLOW) == 0 &&
        S_ISREG(alias.st_mode), "the second copy-up name is a regular file"))
        return false;
    valid = lower_identity(dir, second, second, &alias, uid, gid) && valid;
    valid = check(source.st_nlink == 2 && alias.st_nlink == 2,
        "the copied-up object retains exactly two hard links") && valid;
    valid = check(source.st_dev == alias.st_dev && source.st_ino == alias.st_ino,
        "both copy-up names identify the same live file object") && valid;
    return valid;
}

static void linked_contents(int dir, const char *name, uid_t uid, gid_t gid)
{
    struct stat status;
    int fd = openat(dir, name, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (!check(fd >= 0, "a copy-up alias opens without following a symbolic link"))
        return;
    if (check(fstat(fd, &status) == 0 && S_ISREG(status.st_mode),
        "the opened alias remains a regular file"))
        identity(&status, uid, gid, 0666);
    bytes_match(fd, changed_bytes);
    check(close(fd) == 0, "the copy-up alias descriptor closes");
}

static void copy_up_links(const char *path, uid_t uid, gid_t gid, bool prepare)
{
    struct stat status;
    bool valid;
    int fd = -1, dir = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (!check(dir >= 0, "the dedicated copy-up directory opens without following a link"))
        return;
    valid = check(fstat(dir, &status) == 0 && S_ISDIR(status.st_mode),
        "the copy-up parent is a directory");
    if (valid)
        valid = identity(&status, uid, gid, 0777);
    /* Root owns the inert files, but this isolated parent deliberately grants
     * ordinary users rename permission. No guest-root entry is involved. */
    valid = linked_pair(dir, prepare ? "alias" : "renamed", uid, gid) && valid;
    if (!valid)
        goto out;
    if (prepare) {
        errno = 0;
        if (!check(fstatat(dir, "renamed", &status, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT,
            "the rename destination is initially absent"))
            goto out;
        /* This open itself can trigger copy-up. All lower-owner and alias
         * preconditions above must pass before it is attempted. */
        fd = openat(dir, "source", O_RDWR | O_NOFOLLOW | O_CLOEXEC);
        if (!check(fd >= 0, "one trusted lower hard link opens for an ordinary write"))
            goto out;
        if (!bytes_match(fd, lower_bytes))
            goto out;
        write_bytes(fd, changed_bytes);
        if (check(fstat(fd, &status) == 0 && S_ISREG(status.st_mode),
            "the written copy-up descriptor remains a regular file"))
            identity(&status, uid, gid, 0666);
        linked_pair(dir, "alias", uid, gid);
        linked_contents(dir, "alias", uid, gid);
        check(renameat(dir, "alias", dir, "renamed") == 0,
            "the second hard link can be renamed in the writable fixture directory");
        check(close(fd) == 0, "the written copy-up descriptor closes");
        fd = -1;
    }
    linked_pair(dir, "renamed", uid, gid);
    linked_contents(dir, "source", uid, gid);
    linked_contents(dir, "renamed", uid, gid);
    errno = 0;
    check(fstatat(dir, "alias", &status, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT,
        "the old hard-link name remains absent after rename");
out:
    if (fd >= 0)
        check(close(fd) == 0, "the interrupted copy-up descriptor closes");
    check(close(dir) == 0, "the copy-up directory descriptor closes");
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
        (strcmp(argv[2], "persistence") && strcmp(argv[2], "copy-up") &&
            strcmp(argv[2], "copy-up-links")) ||
        argv[3][0] != '/' || argv[4][0] != '/' ||
        !number(argv[5], &uid) || !number(argv[6], &gid) ||
        !number(argv[7], &lower_uid) || !number(argv[8], &lower_gid) || !uid || !gid) {
        fprintf(stderr, "FAIL: expected prepare|verify persistence|copy-up|copy-up-links ROOT LOWER UID GID LOWER_UID LOWER_GID\n");
        return 2;
    }
    prepare = !strcmp(argv[1], "prepare");
    if (check(getuid() == (uid_t)uid && geteuid() == (uid_t)uid &&
        getgid() == (gid_t)gid && getegid() == (gid_t)gid,
        "the fixture is an ordinary guest process with the expected real/effective IDs")) {
        if (!strcmp(argv[2], "persistence"))
            persistence(argv[3], (uid_t)uid, (gid_t)gid, prepare);
        else if (!strcmp(argv[2], "copy-up"))
            copy_up(argv[4], (uid_t)lower_uid, (gid_t)lower_gid, prepare);
        else
            copy_up_links(argv[4], (uid_t)lower_uid, (gid_t)lower_gid, prepare);
    }
    printf("OWNERSHIP_PERSISTENCE_RESULT case=%s phase=%s checks=%u failures=%u\n",
        argv[2], argv[1], checks, failures);
    return failures ? 1 : 0;
}
