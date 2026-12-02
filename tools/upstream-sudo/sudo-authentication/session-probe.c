/* Observe the real PAM session from the command run by unchanged sudo. */
#define _POSIX_C_SOURCE 200809L
#ifndef _DARWIN_C_SOURCE
#define _DARWIN_C_SOURCE 1
#endif
#include "auth-common.h"
#include <signal.h>

int main(int argc, char **argv)
{
    char input[16] = {0};
    const char *sudo_uid, *sudo_gid;
    struct utmpx entry = {0};
    size_t used = 0;
    pid_t sudo_process;

    if (argc != 5 || argv[3][0] != '/') {
        fprintf(stderr, "FAIL: usage: session-probe CALLER_UID CALLER_GID /TTY SUDO_PID\n");
        return 2;
    }
    (void)id_argument(argv[1]);
    (void)id_argument(argv[2]);
    sudo_process = (pid_t)id_argument(argv[4]);
    auth_check(sudo_process > 0, "the session owner is a valid process");
    auth_check(getuid() == 0 && geteuid() == 0 && getgid() == 0 && getegid() == 0,
        "the authenticated command has the requested root identities");
    sudo_uid = getenv("SUDO_UID");
    sudo_gid = getenv("SUDO_GID");
    auth_check(sudo_uid != NULL && strcmp(sudo_uid, argv[1]) == 0 &&
        sudo_gid != NULL && strcmp(sudo_gid, argv[2]) == 0,
        "sudo records the actual ordinary caller identity");
    auth_check(isatty(STDIN_FILENO), "the authenticated command receives a real terminal");
    auth_check(auth_accounting(argv[3], &entry) && auth_root_session(&entry, sudo_process),
        "the real PAM session is active for root while the command executes");
    if (auth_failures == 0) {
        /* The parent independently observes accounting before releasing us. */
        puts("SUDO_AUTH_COMMAND_READY");
        fflush(stdout);
        alarm(10);
        while (used < sizeof(input) - 1) {
            ssize_t count = read(STDIN_FILENO, input + used, 1);
            if (count < 0 && errno == EINTR)
                continue;
            if (count != 1 || input[used++] == '\n')
                break;
        }
        alarm(0);
        auth_check(strcmp(input, "continue\n") == 0,
            "the observer releases the command after checking the active session");
    }
    printf("SUDO_AUTH_PROBE_RESULT checks=%u failures=%u\n", auth_checks, auth_failures);
    return auth_failures ? 1 : 0;
}
