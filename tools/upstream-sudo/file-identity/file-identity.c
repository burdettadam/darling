/*
 * File identity contracts, independent of sudo and the metadata backend.
 * Public interface sources and execution requirements are in README.md.
 * No implementation or fixture was copied from an external project.
 */
#define _POSIX_C_SOURCE 200809L
#define _DARWIN_C_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

static unsigned checks, failures;

static bool check(bool ok, const char *description)
{
    ++checks;
    if (!ok)
        ++failures;
    printf("%s: %s\n", ok ? "PASS" : "FAIL", description);
    return ok;
}

static void denied(int result, int error, const char *description)
{
    int observed = errno;
    if (result != -1 || observed != error)
        printf("Observed result=%d errno=%d; expected result=-1 errno=%d\n",
            result, observed, error);
    check(result == -1 && observed == error, description);
}

static bool same_object(const struct stat *left, const struct stat *right)
{
    return left->st_dev == right->st_dev && left->st_ino == right->st_ino;
}

static void path_matches(int directory, const char *path, int fd)
{
    struct stat by_path, by_fd;
    if (!check(fstatat(directory, path, &by_path, 0) == 0,
        "pathname metadata is readable") ||
        !check(fstat(fd, &by_fd) == 0, "descriptor metadata is readable"))
        return;
    check(same_object(&by_path, &by_fd), "path and descriptor name the same object");
    check(by_path.st_uid == by_fd.st_uid && by_path.st_gid == by_fd.st_gid &&
        by_path.st_mode == by_fd.st_mode && by_path.st_size == by_fd.st_size &&
        by_path.st_nlink == by_fd.st_nlink,
        "path and descriptor share ownership, mode, size and link count");
}

static void unchanged(int fd, const struct stat *before)
{
    struct stat after;
    if (check(fstat(fd, &after) == 0, "metadata survives a rejected operation"))
        check(same_object(before, &after) && before->st_uid == after.st_uid &&
            before->st_gid == after.st_gid && before->st_mode == after.st_mode,
            "a rejected ownership change leaves the object unchanged");
}

static void relative_descriptor_error(int directory, const char *path, int error,
    const char *description)
{
    struct stat status;
    int opened;

    printf("Relative descriptor case: %s, path=%s\n", description, path);
    errno = 0;
    opened = openat(directory, path, O_RDONLY | O_CLOEXEC);
    denied(opened, error, "openat reports the required directory-descriptor error");
    if (opened >= 0)
        check(close(opened) == 0, "an unexpectedly opened descriptor is closed");
    errno = 0;
    denied(fstatat(directory, path, &status, 0), error,
        "fstatat reports the required directory-descriptor error");
}

static void absolute_descriptor_ignored(int directory, const char *path,
    const struct stat *expected, const char *description)
{
    struct stat status;
    int opened;

    printf("Absolute descriptor case: %s\n", description);
    check(fstatat(directory, path, &status, 0) == 0 && same_object(&status, expected),
        "an absolute metadata query ignores the directory descriptor and finds the expected object");
    opened = openat(directory, path, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (check(opened >= 0, "an absolute open ignores the directory descriptor")) {
        check(fstat(opened, &status) == 0 && same_object(&status, expected),
            "the absolute open returns the expected object");
        check(close(opened) == 0, "the absolute-path descriptor closes successfully");
    }
}

static void descriptor_paths(int directory, int file, const char *absolute_path)
{
    struct stat expected;
    int closed, pipes[2];

    if (!check(fstat(directory, &expected) == 0,
        "the fixture directory supplies an independent object reference"))
        return;

    relative_descriptor_error(-1, "file", EBADF, "negative descriptor");
    absolute_descriptor_ignored(-1, absolute_path, &expected, "negative descriptor");
    closed = dup(directory);
    if (check(closed >= 0, "a live directory descriptor can be duplicated")) {
        if (check(close(closed) == 0, "the duplicate is closed before the invalid-descriptor checks"))
            relative_descriptor_error(closed, "file", EBADF, "closed positive descriptor");
    }

    relative_descriptor_error(file, "file", ENOTDIR, "regular-file descriptor");
    relative_descriptor_error(file, "..", ENOTDIR, "regular-file parent traversal");
    absolute_descriptor_ignored(file, absolute_path, &expected, "regular-file descriptor");
    if (check(pipe(pipes) == 0, "a non-directory pipe descriptor is available")) {
        relative_descriptor_error(pipes[0], "file", ENOTDIR, "pipe descriptor");
        check(close(pipes[0]) == 0, "the pipe reader closes successfully");
        check(close(pipes[1]) == 0, "the pipe writer closes successfully");
    }
}

static void exercise(int directory, int fd)
{
    struct stat original, current = {0}, link_status = {0};
    const uid_t other = 0;
    char bytes[2] = {0};
    int opened, result;

    if (!check(write(fd, "A", 1) == 1, "the newly created file is writable") ||
        !check(fstat(fd, &original) == 0, "the newly created object can be inspected"))
        return;
    check(S_ISREG(original.st_mode) && (original.st_mode & 07777) == 0600,
        "creation records the requested file type and mode");
    check(original.st_uid == geteuid(), "creation records the effective owner's UID");
    path_matches(directory, "file", fd);

    check(linkat(directory, "file", directory, "alias", 0) == 0,
        "a hard link can be created");
    path_matches(directory, "alias", fd);
    check(fstat(fd, &current) == 0 && current.st_nlink == 2,
        "both names contribute to one object's link count");
    check(renameat(directory, "file", directory, "renamed") == 0,
        "rename preserves the open object");
    errno = 0;
    denied(fstatat(directory, "file", &current, 0), ENOENT,
        "the old pathname is absent after rename");
    path_matches(directory, "renamed", fd);
    path_matches(directory, "alias", fd);

    check(symlinkat("renamed", directory, "symlink") == 0,
        "a symbolic link can be created");
    check(fstatat(directory, "symlink", &link_status, AT_SYMLINK_NOFOLLOW) == 0 &&
        S_ISLNK(link_status.st_mode), "a no-follow query describes the symbolic link");
    path_matches(directory, "symlink", fd);

    errno = 0;
    denied(fchown(fd, other, (gid_t)-1), EPERM,
        "an ordinary owner cannot give the file to another UID by descriptor");
    unchanged(fd, &original);
    errno = 0;
    denied(fchownat(directory, "alias", other, (gid_t)-1, 0), EPERM,
        "an ordinary owner cannot give the same object away through another name");
    unchanged(fd, &original);
    check(fchown(fd, (uid_t)-1, (gid_t)-1) == 0,
        "unchanged owner and group sentinels preserve a valid object");
    unchanged(fd, &original);
    errno = 0;
    denied(fchown(-1, (uid_t)-1, (gid_t)-1), EBADF,
        "unchanged sentinels do not hide an invalid descriptor");
    errno = 0;
    denied(fchownat(directory, "missing", (uid_t)-1, (gid_t)-1, 0), ENOENT,
        "unchanged sentinels do not hide a missing pathname");
    errno = 0;
    denied(fchownat(-1, "relative", (uid_t)-1, (gid_t)-1, 0), EBADF,
        "relative ownership changes validate the directory descriptor");

    check(fchmod(fd, 0400) == 0, "mode can change through the existing descriptor");
    path_matches(directory, "alias", fd);
    check(fstatat(directory, "renamed", &current, 0) == 0 &&
        (current.st_mode & 07777) == 0400,
        "all names report the changed mode");
    check(write(fd, "B", 1) == 1,
        "an existing writable descriptor retains its access after chmod");
    errno = 0;
    opened = openat(directory, "alias", O_WRONLY | O_CLOEXEC);
    denied(opened, EACCES, "a new writable open observes the current mode");
    if (opened >= 0)
        check(close(opened) == 0, "an unexpectedly opened descriptor is closed");
    check(fchmod(fd, 0600) == 0, "the owner can restore the original mode");

    check(unlinkat(directory, "renamed", 0) == 0,
        "removing one name preserves the remaining hard link");
    path_matches(directory, "alias", fd);
    check(fstat(fd, &current) == 0 && current.st_nlink == 1,
        "removing one name decrements the object's link count");
    opened = openat(directory, "alias", O_RDONLY | O_CLOEXEC);
    if (check(opened >= 0, "a remaining name can be reopened")) {
        check(fstat(opened, &current) == 0 && same_object(&current, &original) &&
            current.st_uid == original.st_uid && current.st_gid == original.st_gid,
            "reopening preserves object identity and ownership");
        check(close(opened) == 0, "the reopened descriptor closes successfully");
    }
    check(unlinkat(directory, "alias", 0) == 0, "the final name can be removed");
    check(fstat(fd, &current) == 0 && current.st_nlink == 0 &&
        same_object(&current, &original) && current.st_uid == original.st_uid &&
        current.st_gid == original.st_gid,
        "an open but unlinked object retains identity and ownership");
    check(lseek(fd, 0, SEEK_SET) == 0 && read(fd, bytes, sizeof(bytes)) == 2 &&
        memcmp(bytes, "AB", sizeof(bytes)) == 0,
        "an open but unlinked descriptor retains its contents");
    errno = 0;
    denied(fstatat(directory, "symlink", &current, 0), ENOENT,
        "a symbolic link becomes dangling when its target name is removed");

    opened = openat(directory, "alias", O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (check(opened >= 0, "a removed name can identify a newly created file")) {
        check(fstat(opened, &current) == 0 && !same_object(&current, &original) &&
            current.st_size == 0 && current.st_nlink == 1,
            "name reuse creates a distinct object while the old descriptor is live");
        errno = 0;
        result = renameat(directory, "missing", directory, "alias");
        denied(result, ENOENT, "rename reports a missing source");
        unchanged(opened, &current);
        check(close(opened) == 0, "the new object's descriptor closes successfully");
    }
}

int main(int argc, char **argv)
{
    char *path;
    size_t length;
    int directory, fd;

    if (argc != 2 || argv[1][0] != '/' || getuid() == 0 || geteuid() == 0 ||
        getuid() != geteuid()) {
        fprintf(stderr, "FAIL: run as an ordinary guest user: file-identity ABSOLUTE_GUEST_WORK_ROOT\n");
        return 2;
    }
    length = strlen(argv[1]) + sizeof("/darling-file-identity-XXXXXX");
    path = malloc(length);
    if (path == NULL)
        return 2;
    snprintf(path, length, "%s/darling-file-identity-XXXXXX", argv[1]);
    if (mkdtemp(path) == NULL) {
        fprintf(stderr, "FAIL: cannot create the private fixture directory: %s\n", strerror(errno));
        free(path);
        return 2;
    }
    printf("Fixture directory (remove from the host after shutdown): %s\n", path);
    directory = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (!check(directory >= 0, "the private fixture directory is open")) {
        free(path);
        return 1;
    }
    fd = openat(directory, "file", O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (check(fd >= 0, "the initial file is created exclusively")) {
        descriptor_paths(directory, fd, path);
        exercise(directory, fd);
        check(close(fd) == 0, "the original object's final descriptor closes");
    }
    free(path);
    check(close(directory) == 0, "the directory descriptor closes");
    printf("FILE_IDENTITY_RESULT checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
