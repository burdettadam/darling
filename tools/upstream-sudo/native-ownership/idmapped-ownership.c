// Real Linux idmapped-mount qualification. Never a production credential grant.
// The parent must run in an isolated mount namespace on a disposable runner.
// Both mount views are noexec/nosuid/nodev; no host-root set-ID executable.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/mount.h>
#include <sched.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

enum { map_count = 65536, guest_user = 501, guest_group = 20 };
static void require(bool condition, const char *what)
{
    if (!condition) {
        fprintf(stderr, "FAIL: %s (errno=%d: %s)\n", what, errno, strerror(errno));
        exit(1);
    }
}
static void signal_byte(int fd)
{
    require(write(fd, "x", 1) == 1, "send namespace handshake");
}
static void wait_byte(int fd)
{
    char byte;
    require(read(fd, &byte, 1) == 1 && byte == 'x', "receive namespace handshake");
}
static void write_map(pid_t child, const char *name, unsigned host_base)
{
    char path[128], mapping[80];
    int size = snprintf(path, sizeof(path), "/proc/%ld/%s", (long)child, name);
    require(size > 0 && (size_t)size < sizeof(path), "map path");
    size = snprintf(mapping, sizeof(mapping), "0 %u %d\n", host_base, map_count);
    require(size > 0 && (size_t)size < sizeof(mapping), "mapping length");
    int fd = open(path, O_WRONLY | O_CLOEXEC);
    require(fd >= 0, name);
    require(write(fd, mapping, (size_t)size) == size, "write complete map");
    require(close(fd) == 0, "close map");
}
static struct stat metadata(const char *path, uid_t user, gid_t group, mode_t mode)
{
    struct stat value;
    require(stat(path, &value) == 0, path);
    require(value.st_uid == user && value.st_gid == group && (value.st_mode & 07777) == mode,
            "expected owner, group and mode");
    return value;
}
static void guest(const char *backing, const char *view, bool seed)
{
    require(setresgid(0, 0, 0) == 0 && setresuid(0, 0, 0) == 0, "mapped root identity");
    require(getuid() == 0 && geteuid() == 0 && getgid() == 0, "guest root IDs");
    errno = 0;
    require(open(backing, O_RDONLY | O_DIRECTORY | O_CLOEXEC) == -1 && errno == EACCES,
        "guest root cannot open raw native backing directory");
    require(chdir(view) == 0, "mapped root reachable");
    metadata(".", 0, 0, 0700);
    metadata("private", 0, 0, 0600);
    if (seed) {
        int fd = open("data", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
        require(fd >= 0, "create data");
        require(write(fd, "ownership", 9) == 9, "write persistent data");
        require(fchown(fd, guest_user, guest_group) == 0, "native mapped chown");
        require(fsync(fd) == 0 && close(fd) == 0, "persist file");
        require(link("data", "alias") == 0, "native hard link");
    }
    struct stat data = metadata("data", guest_user, guest_group, 0600);
    struct stat alias = metadata("alias", guest_user, guest_group, 0600);
    require(data.st_dev == alias.st_dev && data.st_ino == alias.st_ino &&
        data.st_nlink == 2 && alias.st_nlink == 2, "both paths retain one inode");
    int fd = open("alias", O_RDONLY | O_CLOEXEC);
    require(fd >= 0, "open alias");
    struct stat held;
    require(fstat(fd, &held) == 0 && held.st_uid == guest_user && held.st_gid == guest_group &&
        held.st_ino == data.st_ino && held.st_nlink == 2, "path and descriptor ownership agrees");
    require(close(fd) == 0, "close alias");

    // Restrict traversal through the mounted root without granting access to
    // its root-owned private file. Restored on each fresh guest process.
    require(chmod(".", 0711) == 0, "allow mapped ordinary directory traversal");
    gid_t groups[] = {guest_group, 80};
    require(setgroups(2, groups) == 0, "set supplementary groups in mapped namespace");
    require(setresgid(guest_group, guest_group, 0) == 0 &&
        setresuid(guest_user, guest_user, 0) == 0, "drop to ordinary mapped identity");
    uid_t ruid, euid, suid; gid_t rgid, egid, sgid;
    require(getresuid(&ruid, &euid, &suid) == 0 && getresgid(&rgid, &egid, &sgid) == 0 &&
        ruid == guest_user && euid == guest_user && suid == 0 &&
        rgid == guest_group && egid == guest_group && sgid == 0, "real/effective/saved IDs");
    gid_t observed[2];
    require(getgroups(2, observed) == 2 && observed[0] == guest_group && observed[1] == 80,
        "supplementary groups survive transition");
    errno = 0;
    require(open("private", O_RDONLY | O_CLOEXEC) == -1 && errno == EACCES,
        "ordinary guest denied root-owned private data");
    fd = open("data", O_RDONLY | O_CLOEXEC);
    require(fd >= 0, "ordinary guest reads own data");
    char contents[9];
    require(read(fd, contents, sizeof(contents)) == sizeof(contents) &&
        !memcmp(contents, "ownership", sizeof(contents)), "persistent contents");
    require(close(fd) == 0, "close data");
    require(seteuid(0) == 0 && setegid(0) == 0, "recover saved namespace root");
    require(chmod(".", 0700) == 0, "restore private mount root");
    fd = open(".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    require(fd >= 0 && fsync(fd) == 0 && close(fd) == 0, "persist directory");
}
int main(int argc, char **argv)
{
    require(argc == 5 && (!strcmp(argv[3], "seed") || !strcmp(argv[3], "verify")) &&
        getuid() == 0 && geteuid() == 0, "isolated root harness invocation");
    errno = 0;
    char *end = NULL;
    unsigned long base = strtoul(argv[4], &end, 10);
    require(!errno && argv[4][0] >= '1' && argv[4][0] <= '9' && !*end &&
        base >= map_count && base < 2000000000UL, "valid subordinate ID base");
    const unsigned host_base = (unsigned)base;
    bool seed = !strcmp(argv[3], "seed");
    int ready[2], proceed[2];
    require(pipe2(ready, O_CLOEXEC) == 0 && pipe2(proceed, O_CLOEXEC) == 0, "handshake pipes");
    pid_t child = fork();
    require(child >= 0, "fork guest");
    if (!child) {
        close(ready[0]); close(proceed[1]);
        require(unshare(CLONE_NEWUSER) == 0, "create user namespace");
        signal_byte(ready[1]); close(ready[1]);
        wait_byte(proceed[0]); close(proceed[0]);
        guest(argv[1], argv[2], seed);
        _exit(0);
    }
    close(ready[1]); close(proceed[0]);
    wait_byte(ready[0]); close(ready[0]);
    write_map(child, "uid_map", host_base);
    write_map(child, "gid_map", host_base);
    char path[128];
    require(snprintf(path, sizeof(path), "/proc/%ld/ns/user", (long)child) > 0, "userns path");
    int userns = open(path, O_RDONLY | O_CLOEXEC);
    require(userns >= 0, "retain user namespace");
    int tree = (int)syscall(SYS_open_tree, AT_FDCWD, argv[1], OPEN_TREE_CLONE | OPEN_TREE_CLOEXEC);
    require(tree >= 0, "clone detached mount");
    struct mount_attr attr = { .attr_set = MOUNT_ATTR_IDMAP | MOUNT_ATTR_NOSUID |
        MOUNT_ATTR_NODEV | MOUNT_ATTR_NOEXEC, .userns_fd = (unsigned long long)userns };
    require(syscall(SYS_mount_setattr, tree, "", AT_EMPTY_PATH, &attr, sizeof(attr)) == 0,
        "apply native ID mapping");
    require(syscall(SYS_move_mount, tree, "", AT_FDCWD, argv[2], MOVE_MOUNT_F_EMPTY_PATH) == 0,
        "attach mapped mount");
    close(tree); close(userns);
    metadata(argv[1], 0, 0, 0700);
    metadata(argv[2], host_base, host_base, 0700);
    signal_byte(proceed[1]); close(proceed[1]);
    int status;
    require(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0,
        "mapped guest finished");
    char data[4096];
    require(snprintf(data, sizeof(data), "%s/data", argv[1]) > 0, "backing path");
    metadata(data, guest_user, guest_group, 0600);
    require(snprintf(data, sizeof(data), "%s/data", argv[2]) > 0, "mapped path");
    metadata(data, host_base + guest_user, host_base + guest_group, 0600);
    printf("PASS: native ownership %s; real mapped IDs, hard links, fstat and access controls\n", argv[3]);
    return 0;
}
