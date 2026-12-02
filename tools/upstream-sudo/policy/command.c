/* A disposable policy-test command; it never changes its own identity. */
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc != 2 || (strcmp(argv[1], "caller") != 0 &&
            strcmp(argv[1], "allowed") != 0 && strcmp(argv[1], "denied") != 0)) {
        fputs("FAIL: invalid policy command arguments\n", stderr);
        return 2;
    }
    printf("POLICY_COMMAND tag=%s ruid=%lu euid=%lu rgid=%lu egid=%lu\n",
        argv[1], (unsigned long)getuid(), (unsigned long)geteuid(),
        (unsigned long)getgid(), (unsigned long)getegid());
    return fflush(stdout) == 0 ? 0 : 1;
}
