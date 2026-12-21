/* Linked by the guest's installed xcrun ld after package installation. */
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc != 2 || (strcmp(argv[1], "automatic") && strcmp(argv[1], "explicit")) ||
            getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000)
        return 1;
    return printf("FORK_LINKED_%s\n", argv[1]) < 0 || fflush(stdout) != 0;
}
