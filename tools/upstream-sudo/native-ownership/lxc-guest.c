// Minimal static Linux guest program, not a Darwin execution substitute.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

static int handshake(char phase)
{
    struct sockaddr_un address = { .sun_family = AF_UNIX, .sun_path = "/control.sock" };
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0) return 1;
    char reply = 0;
    int result = connect(fd, (struct sockaddr*)&address, sizeof(address)) != 0 ||
        send(fd, &phase, 1, MSG_NOSIGNAL) != 1 || recv(fd, &reply, 1, 0) != 1 || reply != 'A';
    close(fd);
    return result;
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "after-exec")) {
        uid_t r, e, s;
        gid_t gr, ge, gs, groups[2];
        if (getresuid(&r, &e, &s) || r != 501 || e != 501 || s != 501 ||
            getresgid(&gr, &ge, &gs) || gr != 20 || ge != 20 || gs != 20 ||
            getgroups(2, groups) != 2 || groups[0] != 20 || groups[1] != 80) return 12;
        if (seteuid(0) != -1 || errno != EPERM || setegid(0) != -1 || errno != EPERM) return 13;
        if (open("/state/private", O_RDONLY | O_CLOEXEC) != -1 || errno != EACCES) return 14;
        return handshake('E');
    }
    if (argc != 3) return 1;
    char *end = NULL;
    unsigned long expected = strtoul(argv[1], &end, 10);
    if (!end || *end || expected < 65536 || expected > 2000000000UL) return 1;
    if (getuid() != 0 || geteuid() != 0 || getgid() != 0) return 1;
    FILE *map = fopen("/proc/self/uid_map", "re");
    unsigned inside = 0, outside = 0, count = 0;
    if (!map || fscanf(map, "%u %u %u", &inside, &outside, &count) != 3 ||
        inside != 0 || outside != expected || count != 65536 || fclose(map) != 0) return 2;
    if (handshake('R')) return 9;
    struct stat root, volume;
    struct statvfs flags;
    const unsigned long required = ST_NOSUID | ST_NODEV | ST_NOEXEC;
    if (stat("/", &root) || stat("/state", &volume) || volume.st_dev == root.st_dev ||
        volume.st_uid || volume.st_gid || statvfs("/state", &flags) ||
        (flags.f_flag & required) != required || (flags.f_flag & ST_RDONLY)) return 15;
    if (!strcmp(argv[2], "seed")) {
        if (chown("/state/data", 501, 20) || link("/state/data", "/state/alias")) return 3;
        int dir = open("/state", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
        if (dir < 0 || syncfs(dir) || close(dir)) return 16;
    } else if (strcmp(argv[2], "resume")) return 17;
    gid_t groups[] = {20, 80};
    if (setgroups(2, groups) != 0 || setresgid(20, 20, 0) != 0 || setresuid(501, 501, 0) != 0) return 4;
    if (handshake('U')) return 10;
    struct stat st;
    int data = open("/state/alias", O_RDONLY | O_CLOEXEC);
    if (data < 0 || fstat(data, &st) || st.st_uid != 501 || st.st_gid != 20 ||
        st.st_nlink != 2 || close(data)) return 5;
    errno = 0;
    if (open("/state/private", O_RDONLY | O_CLOEXEC) != -1 || errno != EACCES) return 6;
    if (seteuid(0) || setegid(0) || handshake('S')) return 7;
    int receipt = open("/receipt", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (receipt < 0 || write(receipt, "lxc-mapped\n", 11) != 11 || fsync(receipt) || close(receipt)) return 8;
    if (setresgid(20, 20, 0) || setresuid(501, 501, 0)) return 18;
    execl("/probe", "probe", "after-exec", (char*)NULL);
    return 19;
}
