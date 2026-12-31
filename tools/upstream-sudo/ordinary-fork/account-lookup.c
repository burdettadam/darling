/* Disposable guest account fixture. Exit codes identify the first failed API.
 * Never print account records or accept authentication input.
 */
#define _DARWIN_C_SOURCE 1
#include <errno.h>
#include <fcntl.h>
#include <pwd.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc != 4 || (strcmp(argv[1], "--ordinary") &&
        strcmp(argv[1], "--elevated")) || !argv[2][0]) return 2;
    int elevated = !strcmp(argv[1], "--elevated");
    if (getuid() != 1000 || geteuid() != (elevated ? 0 : 1000) ||
        getgid() != 1000 || getegid() != 1000) return 10;

    const char *check = argv[3];
    if (!strcmp(check, "open-public")) {
        int fd = open("/etc/passwd", O_RDONLY);
        if (fd < 0) return 20;
        if (close(fd)) return 21;
    } else if (!strcmp(check, "open-private")) {
        errno = 0;
        int fd = open("/etc/master.passwd", O_RDONLY);
        if (elevated) {
            if (fd < 0) return 22;
            if (close(fd)) return 23;
        } else {
            int error = errno;
            if (fd >= 0) { close(fd); return 24; }
            if (error != EACCES) return 25;
        }
    } else if (!strcmp(check, "fopen")) {
        FILE *file = fopen(elevated ? "/etc/master.passwd" : "/etc/passwd", "r");
        if (!file) return 30;
        if (fclose(file)) return 31;
    } else if (!strcmp(check, "root")) {
        struct passwd *record = getpwuid(0);
        if (!record || record->pw_uid != 0) return 40;
    } else if (!strcmp(check, "caller")) {
        struct passwd *record = getpwuid(getuid());
        if (!record) return 41;
        if (record->pw_uid != 1000 || record->pw_gid != 1000 ||
            !record->pw_name || strcmp(record->pw_name, argv[2])) return 42;
    } else if (!strcmp(check, "name")) {
        struct passwd *record = getpwnam(argv[2]);
        if (!record || record->pw_uid != 1000 || record->pw_gid != 1000) return 43;
    } else return 2;
    if (getuid() != 1000 || geteuid() != (elevated ? 0 : 1000) ||
        getgid() != 1000 || getegid() != 1000) return 50;
    return 0;
}
