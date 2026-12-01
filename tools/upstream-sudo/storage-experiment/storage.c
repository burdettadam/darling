/*
 * Independently written Linux storage experiment, not a guest authorization
 * implementation. See README.md for public contracts and interpretation.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/xattr.h>
#include <unistd.h>

static const char stat_xattr[] = "user.containers.override_stat";
static const char initial[] = "initial object\n";
static const char changed[] = "changed object\n";
static const char replacement[] = "replacement object\n";
static unsigned checks, failures;

static bool expect(bool ok, const char *expression, int line)
{
    ++checks;
    if (!ok) {
        ++failures;
        printf("FAIL line=%d %s (errno=%d: %s)\n", line, expression,
            errno, strerror(errno));
    }
    return ok;
}
#define EXPECT(expression) expect((errno = 0, !!(expression)), #expression, __LINE__)

static void show_stat(const char *name, const struct stat *st)
{
    printf("STAT %s dev=%ju ino=%ju links=%ju uid=%ju gid=%ju mode=%o\n",
        name, (uintmax_t)st->st_dev, (uintmax_t)st->st_ino,
        (uintmax_t)st->st_nlink, (uintmax_t)st->st_uid,
        (uintmax_t)st->st_gid, st->st_mode & 07777);
}

static bool stat_name(int root, const char *name, struct stat *st)
{
    if (!EXPECT(fstatat(root, name, st, AT_SYMLINK_NOFOLLOW) == 0))
        return false;
    show_stat(name, st);
    return true;
}

static bool same_object(const struct stat *a, const struct stat *b)
{
    return a->st_dev == b->st_dev && a->st_ino == b->st_ino;
}

static void metadata(const struct stat *st, uid_t uid, gid_t gid,
    mode_t mode, nlink_t links)
{
    EXPECT(st->st_uid == uid);
    EXPECT(st->st_gid == gid);
    EXPECT((st->st_mode & 07777) == mode);
    EXPECT(st->st_nlink == links);
}

static void data_at_fd(int fd, const char *expected)
{
    char data[64] = {0};
    ssize_t count = pread(fd, data, sizeof(data), 0);
    if (EXPECT(count == (ssize_t)strlen(expected)))
        EXPECT(memcmp(data, expected, (size_t)count) == 0);
}

static void data_at_name(int root, const char *name, const char *expected)
{
    int fd = openat(root, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (EXPECT(fd >= 0)) {
        data_at_fd(fd, expected);
        EXPECT(close(fd) == 0);
    }
}

static void create_file(int root, const char *name, const char *data)
{
    int fd = openat(root, name, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (EXPECT(fd >= 0)) {
        EXPECT(write(fd, data, strlen(data)) == (ssize_t)strlen(data));
        EXPECT(close(fd) == 0);
    }
}

static void assign(int fd, bool override, uid_t backing_uid, gid_t backing_gid,
    mode_t logical_mode, bool directory)
{
    if (override) {
        char value[64];
        int len = snprintf(value, sizeof(value), "0:0:%o", logical_mode);
        EXPECT(fchown(fd, backing_uid, backing_gid) == 0);
        EXPECT(fchmod(fd, directory ? 0700 : 0600) == 0);
        EXPECT(fsetxattr(fd, stat_xattr, value, (size_t)len, 0) == 0);
    } else {
        EXPECT(fchmod(fd, logical_mode) == 0);
    }
}

static void seed(int root, bool override, uid_t uid, gid_t gid)
{
    const char *names[] = {
        "transient", "persistent", "protected",
        "tamper-read", "tamper-set", "tamper-remove"
    };
    assign(root, override, uid, gid, 0755, true);
    for (size_t i = 0; i < sizeof(names) / sizeof(names[0]); ++i) {
        create_file(root, names[i], initial);
        int fd = openat(root, names[i], O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
        if (EXPECT(fd >= 0)) {
            mode_t mode = i == 2 ? 0400 : i >= 3 ? 0666 : 0644;
            assign(fd, override, uid, gid, mode, false);
            EXPECT(close(fd) == 0);
        }
    }
    EXPECT(linkat(root, "transient", root, "transient-alias", 0) == 0);
    EXPECT(linkat(root, "persistent", root, "persistent-alias", 0) == 0);
    EXPECT(mkdirat(root, "directory", 0700) == 0);
    int dir = openat(root, "directory", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (EXPECT(dir >= 0)) {
        assign(dir, override, uid, gid, 0755, true);
        EXPECT(close(dir) == 0);
    }
    /* User xattrs cannot represent symlink metadata. Do not invent a record. */
    EXPECT(symlinkat("persistent-alias", root, "symlink") == 0);
    if (override)
        EXPECT(fchownat(root, "symlink", uid, gid, AT_SYMLINK_NOFOLLOW) == 0);
}

static void pair(int root, const char *first, const char *second,
    const struct stat *identity, uid_t uid, gid_t gid, nlink_t links)
{
    struct stat a, b;
    if (!stat_name(root, first, &a) || !stat_name(root, second, &b))
        return;
    EXPECT(same_object(&a, &b));
    if (identity)
        EXPECT(same_object(&a, identity));
    metadata(&a, uid, gid, 0640, links);
    metadata(&b, uid, gid, 0640, links);
}

static void mutate(int root, const char *name, uid_t uid, gid_t gid)
{
    EXPECT(fchownat(root, name, uid, gid, 0) == 0);
    EXPECT(fchmodat(root, name, 0640, 0) == 0);
}

static void replace_data(int root, const char *name)
{
    int fd = openat(root, name, O_WRONLY | O_TRUNC | O_NOFOLLOW | O_CLOEXEC);
    if (EXPECT(fd >= 0)) {
        EXPECT(write(fd, changed, strlen(changed)) == (ssize_t)strlen(changed));
        EXPECT(close(fd) == 0);
    }
}

static void transient_case(int root, uid_t uid, gid_t gid)
{
    struct stat original, alias, current;
    if (!stat_name(root, "transient", &original) ||
        !stat_name(root, "transient-alias", &alias))
        return;
    EXPECT(same_object(&original, &alias));
    EXPECT(original.st_nlink == 2 && alias.st_nlink == 2);
    int held = openat(root, "transient", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (!EXPECT(held >= 0))
        return;
    if (EXPECT(fstat(held, &current) == 0))
        EXPECT(same_object(&original, &current));

    /* Ownership/mode mutation forces copy-up; the old FD stays open. */
    mutate(root, "transient", uid, gid);
    pair(root, "transient", "transient-alias", &original, uid, gid, 2);
    if (EXPECT(fstat(held, &current) == 0)) {
        show_stat("held-after-copy-up", &current);
        EXPECT(same_object(&original, &current));
        metadata(&current, uid, gid, 0640, 2);
    }
    EXPECT(linkat(root, "transient", root, "third", 0) == 0);
    EXPECT(renameat(root, "transient", root, "renamed") == 0);
    pair(root, "renamed", "third", &original, uid, gid, 3);
    EXPECT(unlinkat(root, "renamed", 0) == 0);
    EXPECT(unlinkat(root, "transient-alias", 0) == 0);
    if (stat_name(root, "third", &current))
        metadata(&current, uid, gid, 0640, 1);
    replace_data(root, "third");
    data_at_fd(held, changed);
    EXPECT(unlinkat(root, "third", 0) == 0);
    if (EXPECT(fstat(held, &current) == 0)) {
        show_stat("held-after-last-unlink", &current);
        EXPECT(same_object(&original, &current));
        metadata(&current, uid, gid, 0640, 0);
    }
    data_at_fd(held, changed);
    create_file(root, "transient", replacement);
    if (stat_name(root, "transient", &current))
        EXPECT(!same_object(&original, &current));
    data_at_fd(held, changed);
    data_at_name(root, "transient", replacement);
    EXPECT(close(held) == 0);
}

static void exercise(int root, uid_t uid, gid_t gid, bool native)
{
    transient_case(root, uid, gid);
    mutate(root, "persistent", uid, gid);
    pair(root, "persistent", "persistent-alias", NULL, uid, gid, 2);
    EXPECT(renameat(root, "persistent", root, "persistent-renamed") == 0);
    EXPECT(linkat(root, "persistent-renamed", root, "persistent-third", 0) == 0);
    replace_data(root, "persistent-renamed");
    pair(root, "persistent-renamed", "persistent-alias", NULL, uid, gid, 3);
    data_at_name(root, "persistent-alias", changed);

    struct stat target_before, target_after, link;
    bool have_target = stat_name(root, "persistent-alias", &target_before);
    /* Mounted lanes use distinct link/target owners to catch accidental follow. */
    uid_t link_uid = native ? uid : uid + 1;
    gid_t link_gid = native ? gid : gid + 1;
    EXPECT(fchownat(root, "symlink", link_uid, link_gid, AT_SYMLINK_NOFOLLOW) == 0);
    if (stat_name(root, "symlink", &link)) {
        EXPECT(S_ISLNK(link.st_mode));
        EXPECT(link.st_uid == link_uid && link.st_gid == link_gid);
    }
    if (have_target && stat_name(root, "persistent-alias", &target_after)) {
        EXPECT(same_object(&target_before, &target_after));
        EXPECT(target_before.st_uid == target_after.st_uid);
        EXPECT(target_before.st_gid == target_after.st_gid);
        EXPECT(target_before.st_mode == target_after.st_mode);
    }
    EXPECT(renameat(root, "symlink", root, "symlink-renamed") == 0);
    EXPECT(fchownat(root, "directory", uid, gid, 0) == 0);
    EXPECT(fchmodat(root, "directory", 0750, 0) == 0);
}

static void restarted(int root, uid_t uid, gid_t gid, bool native)
{
    struct stat st;
    pair(root, "persistent-renamed", "persistent-alias", NULL, uid, gid, 3);
    pair(root, "persistent-renamed", "persistent-third", NULL, uid, gid, 3);
    data_at_name(root, "persistent-renamed", changed);
    data_at_name(root, "persistent-alias", changed);
    data_at_name(root, "transient", replacement);
    errno = 0;
    EXPECT(fstatat(root, "persistent", &st, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT);
    EXPECT(fstatat(root, "third", &st, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT);
    EXPECT(fstatat(root, "transient-alias", &st, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT);
    if (stat_name(root, "symlink-renamed", &st)) {
        EXPECT(S_ISLNK(st.st_mode));
        EXPECT(st.st_uid == (native ? uid : uid + 1));
        EXPECT(st.st_gid == (native ? gid : gid + 1));
    }
    char target[64] = {0};
    ssize_t len = readlinkat(root, "symlink-renamed", target, sizeof(target));
    EXPECT(len == (ssize_t)strlen("persistent-alias"));
    EXPECT(len == (ssize_t)strlen("persistent-alias") &&
        memcmp(target, "persistent-alias", strlen("persistent-alias")) == 0);
    if (stat_name(root, "directory", &st)) {
        EXPECT(S_ISDIR(st.st_mode));
        EXPECT(st.st_uid == uid && st.st_gid == gid);
        EXPECT((st.st_mode & 07777) == 0750);
    }
}

static bool denied_xattr(int error)
{
    return error == ENODATA || error == EPERM || error == EACCES || error == EOPNOTSUPP;
}

static int open_probe(int root, const char *name)
{
    int fd = openat(root, name, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    EXPECT(fd >= 0);
    return fd;
}

static void denied_read(int root, const char *name)
{
    struct stat st;
    if (stat_name(root, name, &st))
        metadata(&st, 0, 0, 0400, 1);
    errno = 0;
    int fd = openat(root, name, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    int error = errno;
    EXPECT(fd == -1 && (error == EACCES || error == EPERM));
    if (fd >= 0)
        EXPECT(close(fd) == 0);
}

static void probe(int root, bool override)
{
    printf("PROBE native_uid=%ju native_gid=%ju\n", (uintmax_t)getuid(), (uintmax_t)getgid());
    EXPECT(getuid() != 0);
    denied_read(root, "protected");
    puts("BOUNDARY: native denial is expected; no guest-root credential bridge is present");
    if (!override)
        return;

    int error;
    int fd = open_probe(root, "tamper-read");
    if (fd >= 0) {
        char value[128], names[1024];
        errno = 0;
        ssize_t count = fgetxattr(fd, stat_xattr, value, sizeof(value));
        error = errno;
        printf("XATTR get result=%zd errno=%d\n", count, error);
        EXPECT(count == -1 && denied_xattr(error));
        count = flistxattr(fd, names, sizeof(names));
        if (EXPECT(count >= 0)) {
            bool exposed = false;
            for (ssize_t offset = 0; offset < count;) {
                size_t len = strnlen(names + offset, (size_t)(count - offset));
                if (!EXPECT(len < (size_t)(count - offset)))
                    break;
                if (strcmp(names + offset, stat_xattr) == 0)
                    exposed = true;
                offset += (ssize_t)len + 1;
            }
            EXPECT(!exposed);
        }
        EXPECT(close(fd) == 0);
    }
    fd = open_probe(root, "tamper-set");
    if (fd >= 0) {
        errno = 0;
        int result = fsetxattr(fd, stat_xattr, "501:20:600", 10, 0);
        error = errno;
        printf("XATTR set result=%d errno=%d\n", result, error);
        EXPECT(result == -1 && denied_xattr(error));
        EXPECT(close(fd) == 0);
    }
    fd = open_probe(root, "tamper-remove");
    if (fd >= 0) {
        errno = 0;
        int result = fremovexattr(fd, stat_xattr);
        error = errno;
        printf("XATTR remove result=%d errno=%d\n", result, error);
        EXPECT(result == -1 && denied_xattr(error));
        EXPECT(close(fd) == 0);
    }
}

static void backing(int root, uid_t uid, bool override)
{
    const char *names[] = {".", "persistent-renamed", "persistent-third",
        "directory", "symlink-renamed"};
    for (size_t i = 0; i < sizeof(names) / sizeof(names[0]); ++i) {
        struct stat st;
        if (!stat_name(root, names[i], &st))
            continue;
        if (!override || S_ISLNK(st.st_mode))
            continue;
        /* Storage suitability: the invoking user must manage backing objects. */
        EXPECT(st.st_uid == uid);
        EXPECT((st.st_mode & 0600) == 0600);
        if (S_ISDIR(st.st_mode))
            EXPECT((st.st_mode & 0700) == 0700);
        int fd = open_probe(root, names[i]);
        if (fd >= 0) {
            char value[128] = {0};
            ssize_t count = fgetxattr(fd, stat_xattr, value, sizeof(value) - 1);
            if (EXPECT(count > 0))
                printf("BACKING %s %s=%s\n", names[i], stat_xattr, value);
            EXPECT(close(fd) == 0);
        }
    }
}

static void backing_access(int root, bool override, uid_t uid, gid_t gid)
{
    EXPECT(getuid() != 0);
    if (override) {
        struct stat st;
        if (stat_name(root, "protected", &st))
            metadata(&st, uid, gid, 0600, 1);
        data_at_name(root, "protected", initial);
    } else {
        denied_read(root, "protected");
    }
}

static unsigned long parse_id(const char *s)
{
    char *end;
    errno = 0;
    unsigned long id = strtoul(s, &end, 10);
    if (errno || !*s || *end || *s == '-' || id > UINT32_MAX - 1) {
        fprintf(stderr, "invalid ID: %s\n", s);
        exit(2);
    }
    return id;
}

int main(int argc, char **argv)
{
    if (argc != 6 || (strcmp(argv[3], "native") && strcmp(argv[3], "default") &&
            strcmp(argv[3], "override-stat"))) {
        fprintf(stderr, "usage: %s seed|init|exercise|restart|probe|backing|backing-access|outside ROOT native|default|override-stat UID GID\n", argv[0]);
        return 2;
    }
    setvbuf(stdout, NULL, _IOLBF, 0);
    bool override = strcmp(argv[3], "override-stat") == 0;
    uid_t uid = (uid_t)parse_id(argv[4]);
    gid_t gid = (gid_t)parse_id(argv[5]);
    int root = open(argv[2], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (!EXPECT(root >= 0))
        return 2;
    if (strcmp(argv[1], "seed") == 0)
        seed(root, override, uid, gid);
    else if (strcmp(argv[1], "init") == 0)
        assign(root, override, uid, gid, 0755, true);
    else if (strcmp(argv[1], "exercise") == 0)
        exercise(root, uid, gid, strcmp(argv[3], "native") == 0);
    else if (strcmp(argv[1], "restart") == 0)
        restarted(root, uid, gid, strcmp(argv[3], "native") == 0);
    else if (strcmp(argv[1], "probe") == 0)
        probe(root, override);
    else if (strcmp(argv[1], "backing") == 0)
        backing(root, uid, override);
    else if (strcmp(argv[1], "backing-access") == 0)
        backing_access(root, override, uid, gid);
    else if (strcmp(argv[1], "outside") == 0) {
        EXPECT(getuid() != 0);
        denied_read(root, "host-root-protected");
    }
    else {
        fprintf(stderr, "unknown phase: %s\n", argv[1]);
        return 2;
    }
    EXPECT(close(root) == 0);
    printf("STORAGE_RESULT phase=%s lane=%s checks=%u failures=%u\n",
        argv[1], argv[3], checks, failures);
    return failures ? 1 : 0;
}
