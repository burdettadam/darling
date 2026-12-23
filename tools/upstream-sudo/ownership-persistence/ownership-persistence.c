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
#ifdef TEST_UNATTACHED_STAT
#include <dlfcn.h>
#endif
#ifdef __APPLE__
#include <sys/attr.h>
#include <limits.h>
#include "../policy/legacy-stat.h"

_Static_assert(sizeof(((struct stat *)0)->st_ino) == 8, "modern stat ABI required");
#endif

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

#ifdef __APPLE__
static bool attributes_match(int dir, const char *path, int fd, const char *label,
    const struct stat *status, bool report);
#endif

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
#ifdef __APPLE__
            const char *names[] = {"renamed", "alias"};
            for (size_t i = 0; i < sizeof(names) / sizeof(names[0]); ++i) {
                char absolute[PATH_MAX];
                int n = snprintf(absolute, sizeof(absolute), "%s/%s", path, names[i]);
                if (!check(n > 0 && (size_t)n < sizeof(absolute), "persistent pathname is complete"))
                    continue;
                check(legacy_stat_matches(absolute, fd, current.st_dev, current.st_uid, current.st_gid,
                        current.st_mode, current.st_nlink, current.st_size),
                    "legacy stat and fstat agree with the modern open object");
                check(attributes_match(AT_FDCWD, absolute, -1, names[i], &current, false),
                    "absolute getattrlist agrees with the open object");
            }
            check(attributes_match(dir, "renamed", fd, "persistent-fd", &current, false),
                "persistent descriptor attributes agree with fstat");
            check(attributes_match(dir, "renamed", -1, "persistent-name", &current, false),
                "renamed file attributes agree with the open object");
            check(attributes_match(dir, "alias", -1, "persistent-alias", &current, false),
                "persistent alias attributes agree with the open object");
#endif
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
    printf("COPY_UP_OBJECT %s %s dev=%ju ino=%ju uid=%ju gid=%ju mode=%04o links=%ju\n",
        label, view, (uintmax_t)status->st_dev, (uintmax_t)status->st_ino,
        (uintmax_t)status->st_uid, (uintmax_t)status->st_gid,
        (unsigned)(status->st_mode & 07777), (uintmax_t)status->st_nlink);
}

#ifdef __APPLE__
/* Same Darwin fixed attribute request as policy/command.c. Keep the file ID
 * four-byte aligned on the wire and read it without an unaligned cast. */
static bool attributes_match(int dir, const char *path, int fd, const char *label,
    const struct stat *status, bool report)
{
    struct attrlist request = { .bitmapcount = ATTR_BIT_MAP_COUNT,
        .commonattr = ATTR_CMN_DEVID | ATTR_CMN_OWNERID | ATTR_CMN_GRPID |
            ATTR_CMN_ACCESSMASK | ATTR_CMN_FILEID,
        .fileattr = ATTR_FILE_LINKCOUNT };
    uint32_t words[8] = {0};
    uint64_t inode;
    const char *view = fd >= 0 ? "fgetattrlist" :
        dir == AT_FDCWD ? "getattrlist" : "getattrlistat";
    int result;
    if (fd >= 0)
        result = fgetattrlist(fd, &request, words, sizeof(words), 0);
    else if (dir == AT_FDCWD)
        result = getattrlist(path, &request, words, sizeof(words), FSOPT_NOFOLLOW);
    else
        result = getattrlistat(dir, path, &request, words, sizeof(words), FSOPT_NOFOLLOW);
    if (result != 0) {
        printf("COPY_UP_OBJECT %s %s errno=%d\n", label, view, errno);
        return false;
    }
    if (words[0] != sizeof(words)) {
        printf("COPY_UP_OBJECT %s %s length=%u\n", label, view, words[0]);
        return false;
    }
    memcpy(&inode, &words[5], sizeof(inode));
    bool match = words[1] == (uint32_t)status->st_dev && inode == status->st_ino &&
        words[2] == status->st_uid && words[3] == status->st_gid &&
        (words[4] & 07777) == (status->st_mode & 07777) && words[7] == status->st_nlink;
    if (report || !match)
        printf("COPY_UP_OBJECT %s %s dev=%u ino=%ju uid=%u gid=%u mode=%04o links=%u\n",
            label, view, words[1], (uintmax_t)inode, words[2], words[3], words[4] & 07777, words[7]);
    return match;
}
#endif

static bool same_metadata(const struct stat *a, const struct stat *b)
{
    return a->st_dev == b->st_dev && a->st_ino == b->st_ino &&
        a->st_mode == b->st_mode && a->st_uid == b->st_uid &&
        a->st_gid == b->st_gid && a->st_nlink == b->st_nlink;
}

/* A writable open can itself copy up the file. Compare the current name
 * with that open descriptor, never with the previous layer's inode. */
static bool copy_up_identity(int dir, const char *path, const char *label, int fd,
    const struct stat *status, uid_t uid, gid_t gid, const char *expected, int *retained)
{
    struct stat opened;
    bool inspect = fd < 0;
    bool valid = identity(status, uid, gid, 0666);
#ifdef __APPLE__
    valid = check(attributes_match(dir, path, -1, label, status, !valid),
        "Darwin pathname attributes agree with the no-follow stat") && valid;
#endif
    if (!valid)
        report_object(label, "path", status);
    if (inspect)
        fd = openat(dir, path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK | O_NOCTTY);
    if (fd < 0) {
        printf("COPY_UP_OBJECT %s openat errno=%d\n", label, errno);
        return check(false, "the copy-up object opens for read-only inspection");
    }
    if (fstat(fd, &opened) == 0) {
        if (!inspect)
            valid = identity(&opened, uid, gid, 0666) && valid;
        valid = check(same_metadata(&opened, status),
            "descriptor and path identify the same object with matching metadata") && valid;
#ifdef __APPLE__
        valid = check(attributes_match(dir, path, fd, label, &opened, !valid),
            "Darwin descriptor attributes agree with fstat") && valid;
#endif
        if (!valid)
            report_object(label, "fd", &opened);
        else if (expected)
            valid = bytes_match(fd, expected);
    } else {
        printf("COPY_UP_OBJECT %s fstat errno=%d\n", label, errno);
        valid = check(false, "metadata is readable on the copy-up descriptor");
    }
    if (inspect) {
        if (retained)
            *retained = fd;
        else
            valid = check(close(fd) == 0, "the inspection descriptor closes") && valid;
    }
    return valid;
}

static bool single_object(const char *path, int fd, uid_t uid, gid_t gid, const char *expected)
{
    struct stat status;
    return check(lstat(path, &status) == 0 && S_ISREG(status.st_mode),
        "the selected copy-up object is a regular file") &&
        check(status.st_nlink == 1, "the single copy-up object has exactly one public name") &&
        copy_up_identity(AT_FDCWD, path, "single", fd, &status, uid, gid, expected, NULL);
}

static void copy_up(const char *path, uid_t uid, gid_t gid, bool prepare)
{
    int fd;
    if (!single_object(path, -1, uid, gid, prepare ? lower_bytes : NULL))
        return;
    fd = open(path, (prepare ? O_RDWR : O_RDONLY) | O_NOFOLLOW | O_CLOEXEC);
    if (!check(fd >= 0, "the public fixture opens through its ordinary guest pathname"))
        return;
    if (!single_object(path, fd, uid, gid, NULL))
        goto out;
    if (prepare && (!bytes_match(fd, lower_bytes) || !write_bytes(fd, changed_bytes) ||
            !single_object(path, fd, uid, gid, NULL)))
        goto out;
    bytes_match(fd, changed_bytes);
out:
    check(close(fd) == 0, "the copy-up descriptor closes");
}

static bool linked_pair(int dir, const char *second, int source_fd, uid_t uid, gid_t gid,
    const char *expected)
{
    struct stat source, alias;
    bool valid;
    if (!check(fstatat(dir, "source", &source, AT_SYMLINK_NOFOLLOW) == 0 &&
        S_ISREG(source.st_mode), "the first copy-up name is a regular file"))
        return false;
    /* Keep both inspection descriptors live together, but never compare
     * lower inodes with identities observed after the writable open. */
    int retained = -1;
    valid = copy_up_identity(dir, "source", "source", source_fd, &source, uid, gid, expected, &retained);
    if (!check(fstatat(dir, second, &alias, AT_SYMLINK_NOFOLLOW) == 0 &&
        S_ISREG(alias.st_mode), "the second copy-up name is a regular file")) {
        valid = false;
        goto out;
    }
    valid = copy_up_identity(dir, second, second, -1, &alias, uid, gid, expected, NULL) && valid;
    valid = check(source.st_nlink == 2 && alias.st_nlink == 2,
        "the copied-up object retains exactly two hard links") && valid;
    valid = check(source.st_dev == alias.st_dev && source.st_ino == alias.st_ino,
        "both copy-up names identify the same live file object") && valid;
out:
    if (retained >= 0)
        valid = check(close(retained) == 0, "the first inspection descriptor closes") && valid;
    return valid;
}

static bool linked_contents(int dir, const char *name, uid_t uid, gid_t gid)
{
    struct stat status;
    int fd = openat(dir, name, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (!check(fd >= 0, "a copy-up alias opens without following a symbolic link"))
        return false;
    bool valid = check(fstat(fd, &status) == 0 && S_ISREG(status.st_mode),
        "the opened alias remains a regular file") && identity(&status, uid, gid, 0666);
    valid = bytes_match(fd, changed_bytes) && valid;
    return check(close(fd) == 0, "the copy-up alias descriptor closes") && valid;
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
    if (valid) {
        /* A mirrored directory can disagree with the expected lower owner
         * even when both lower files still match. Check both guest views. */
        struct stat named;
        valid = identity(&status, uid, gid, 0777);
        if (lstat(path, &named) == 0) {
            valid = check(same_metadata(&named, &status),
                "copy-up parent path and descriptor agree") && valid;
            if (!valid)
                report_object("parent", "path", &named);
        } else {
            printf("COPY_UP_OBJECT parent lstat errno=%d\n", errno);
            valid = check(false, "the copy-up parent path is readable");
        }
        if (!valid)
            report_object("parent", "fd", &status);
    }
    /* Root owns the inert files, but this isolated parent deliberately grants
     * ordinary users rename permission. No guest-root entry is involved. */
    valid = linked_pair(dir, prepare ? "alias" : "renamed", -1, uid, gid,
        prepare ? lower_bytes : NULL) && valid;
    if (!valid) {
        /* A restart verification after failed preparation is still a failed
         * case, but it cannot establish loss of a successfully copied link. */
        if (prepare)
            puts("COPY_UP_LINKS checkpoint=precondition-rejected");
        goto out;
    }
    if (prepare) {
        errno = 0;
        if (!check(fstatat(dir, "renamed", &status, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT,
            "the rename destination is initially absent"))
            goto out;
        /* This open itself can trigger copy-up. All lower-owner and alias
         * preconditions above must pass before it is attempted. */
        puts("COPY_UP_LINKS checkpoint=preconditions-passed");
        fd = openat(dir, "source", O_RDWR | O_NOFOLLOW | O_CLOEXEC);
        if (!check(fd >= 0, "one trusted lower hard link opens for an ordinary write"))
            goto out;
        if (!linked_pair(dir, "alias", fd, uid, gid, NULL) || !bytes_match(fd, lower_bytes) ||
            !write_bytes(fd, changed_bytes))
            goto out;
        puts("COPY_UP_LINKS checkpoint=write-completed");
        valid = linked_pair(dir, "alias", fd, uid, gid, NULL);
        if (!linked_contents(dir, "alias", uid, gid) || !valid)
            goto out;
        if (check(renameat(dir, "alias", dir, "renamed") == 0,
            "the second hard link can be renamed in the writable fixture directory"))
            puts("COPY_UP_LINKS checkpoint=rename-completed");
        check(close(fd) == 0, "the written copy-up descriptor closes");
        fd = -1;
    }
    linked_pair(dir, "renamed", -1, uid, gid, NULL);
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

/* Compare pathname and descriptor metadata with the expected ownership supplied
 * by the fixture, which may come from an initrd or a native writable file. */
static void native_owner(const char *path, uid_t uid, gid_t gid)
{
#ifdef TEST_UNATTACHED_STAT
    int (*probe)(size_t) = (int (*)(size_t))dlsym(RTLD_DEFAULT, "__darling_test_unattached_stat");
    long page = sysconf(_SC_PAGESIZE);
    int result = probe && page > 0 ? probe((size_t)page) : -1;
    if (result || stat("/opt/ownership", &(struct stat){0}) != 0) {
        fprintf(stderr, "FAIL: unattached stat probe result=%d\n", result);
        ++failures;
        return;
    }
    puts("FORK_UNATTACHED_STAT_REFUSED");
#endif
    struct stat by_path, by_link, by_at, by_fd;
    int fd;
    if (!check(stat(path, &by_path) == 0, "native pathname stat succeeds"))
        return;
    if (!check(by_path.st_uid == uid && by_path.st_gid == gid,
        "native pathname stat reports the recorded file owner"))
        report_object("native-owner", "stat", &by_path);
    if (check(lstat(path, &by_link) == 0, "native pathname lstat succeeds"))
        check(same_metadata(&by_link, &by_path),
            "stat and lstat agree on the native file owner");
    if (check(fstatat(AT_FDCWD, path, &by_at, AT_SYMLINK_NOFOLLOW) == 0,
        "native pathname fstatat succeeds"))
        check(same_metadata(&by_at, &by_path),
            "stat and fstatat agree on the native file owner");
    fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (!check(fd >= 0, "native file opens without following a link"))
        return;
    if (check(fstat(fd, &by_fd) == 0, "native descriptor fstat succeeds")) {
        check(same_metadata(&by_fd, &by_path),
            "stat and fstat agree on the native file owner");
#ifdef __APPLE__
        check(attributes_match(AT_FDCWD, path, -1, "native-owner", &by_path, true),
            "getattrlist agrees with native pathname stat");
        check(attributes_match(AT_FDCWD, path, fd, "native-owner", &by_fd, true),
            "fgetattrlist agrees with native descriptor fstat");
#endif
    }
    check(close(fd) == 0, "native descriptor closes");
}

static int observe_installed_metadata(int argc, char **argv)
{
    uintmax_t uid, gid;
    if (argc < 5 || argc > 36 || !number(argv[2], &uid) || !number(argv[3], &gid) ||
        !uid || !gid || getuid() != (uid_t)uid || geteuid() != (uid_t)uid ||
        getgid() != (gid_t)gid || getegid() != (gid_t)gid)
        return 2;
    for (int index = 4; index < argc; ++index) {
        if (argv[index][0] != '/')
            return 2;
    }

    unsigned matched = 0, refused = 0, errors = 0;
    for (int index = 4; index < argc; ++index) {
        struct stat by_path, by_fd;
        const char *path = argv[index];
        const char *result = "path-error";
        bool path_observed = false, descriptor_observed = false;
        if (lstat(path, &by_path) == 0 && (S_ISREG(by_path.st_mode) || S_ISDIR(by_path.st_mode))) {
            path_observed = true;
            int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
            if (fd < 0) {
                result = (errno == EACCES || errno == EPERM) ? "open-refused" : "open-error";
            } else {
                result = "descriptor-error";
                if (fstat(fd, &by_fd) == 0) {
                    descriptor_observed = true;
                    result = same_metadata(&by_path, &by_fd) ? "matched" : "mismatch";
                }
                if (close(fd))
                    result = "close-error";
            }
        }
        if (!strcmp(result, "matched"))
            ++matched;
        else if (!strcmp(result, "open-refused"))
            ++refused;
        else
            ++errors;
        printf("INSTALLED_METADATA row=%u result=%s\n", (unsigned)(index - 3), result);
        /* These observations are diagnostic only. The independent installer
         * manifest is compared by the host reader, not inferred from either API. */
        printf("INSTALLED_METADATA_VALUES row=%u path=", (unsigned)(index - 3));
        if (path_observed)
            printf("%ju:%ju:%o", (uintmax_t)by_path.st_uid, (uintmax_t)by_path.st_gid, (unsigned)by_path.st_mode);
        else
            printf("-");
        printf(" descriptor=");
        if (descriptor_observed)
            printf("%ju:%ju:%o", (uintmax_t)by_fd.st_uid, (uintmax_t)by_fd.st_gid, (unsigned)by_fd.st_mode);
        else
            printf("-");
        putchar('\n');
    }
    printf("INSTALLED_METADATA_RESULT matched=%u refused=%u errors=%u\n", matched, refused, errors);
    return errors || !matched ? 1 : 0;
}

int main(int argc, char **argv)
{
    if (argc > 1 && !strcmp(argv[1], "installed-metadata"))
        return observe_installed_metadata(argc, argv);
#ifdef TEST_UNATTACHED_STAT
    if (argc == 2 && (!strcmp(argv[1], "attached-stat") || !strcmp(argv[1], "resumed-stat"))) {
        int resume = !strcmp(argv[1], "resumed-stat");
        const char *symbol = resume ? "__darling_test_resumed_stat" : "__darling_test_attached_stat";
        int (*probe)(size_t) = (int (*)(size_t))dlsym(RTLD_DEFAULT, symbol);
        long page = sysconf(_SC_PAGESIZE);
        if (!probe || page <= 0 || getuid() != 1000 || geteuid() != 1000 ||
            getgid() != 1000 || getegid() != 1000)
            return 2;
        int result = probe((size_t)page);
        if (result || getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000) {
            fprintf(stderr, "FAIL: %s probe result=%d\n", argv[1], result);
            return 1;
        }
        puts(resume ? "INDEXED_RESUMED_STAT" : "INDEXED_ATTACHED_STAT");
        return 0;
    }
#endif
    uintmax_t uid, gid, lower_uid, lower_gid;
    bool prepare;
    if (argc != 9 || (strcmp(argv[1], "prepare") && strcmp(argv[1], "verify")) ||
        (strcmp(argv[2], "persistence") && strcmp(argv[2], "copy-up") &&
            strcmp(argv[2], "copy-up-links") && strcmp(argv[2], "fresh-links") &&
            strcmp(argv[2], "resumed-links") && strcmp(argv[2], "native-owner")) ||
        argv[3][0] != '/' || argv[4][0] != '/' ||
        !number(argv[5], &uid) || !number(argv[6], &gid) ||
        !number(argv[7], &lower_uid) || !number(argv[8], &lower_gid) || !uid || !gid) {
        fprintf(stderr, "FAIL: expected prepare|verify persistence|copy-up|copy-up-links|fresh-links|resumed-links|native-owner ROOT LOWER UID GID LOWER_UID LOWER_GID\n");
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
        else if (!strcmp(argv[2], "native-owner"))
            native_owner(argv[4], (uid_t)lower_uid, (gid_t)lower_gid);
        else
            copy_up_links(argv[4], (uid_t)lower_uid, (gid_t)lower_gid, prepare);
    }
    printf("OWNERSHIP_PERSISTENCE_RESULT case=%s phase=%s checks=%u failures=%u\n",
        argv[2], argv[1], checks, failures);
    return failures ? 1 : 0;
}
