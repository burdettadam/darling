/* Observable command behavior through sudo; no privilege transition lives here. */
#define _POSIX_C_SOURCE 200809L
#include "../contracts/contract-ids.h"
#include <fcntl.h>
#include <signal.h>
#include <stdbool.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>

static unsigned failures;
static volatile sig_atomic_t term_received;

static void require(bool success, const char *message)
{
    if (!success) {
        printf("FAIL: command probe %s\n", message);
        ++failures;
    }
}

static bool environment_is(const char *name, const char *expected)
{
    const char *value = getenv(name);
    return value != NULL && strcmp(value, expected) == 0;
}

static void receive_term(int number)
{
    term_received = number;
}

int main(int argc, char **argv)
{
    uint32_t uid, gid;
    const char *mode;
    if (argc < 6) {
        fprintf(stderr, "FAIL: usage: command-probe CASE UID GID ORIGIN_UID ORIGIN_GID [ARGUMENT ...]\n");
        return 2;
    }
    mode = argv[1];
    uid = id_argument(argv[2]);
    gid = id_argument(argv[3]);
    (void)id_argument(argv[4]);
    (void)id_argument(argv[5]);
    require(getuid() == uid && geteuid() == uid, "real and effective UID match runas");
    require(getgid() == gid && getegid() == gid, "real and effective GID match runas");

    if (strcmp(mode, "argv") == 0) {
        const char *expected[] = {"", "two words", "-literal", "semi;colon", "$(literal)", "line\nbreak"};
        require(argc == 12, "argument count is preserved");
        if (argc == 12) {
            for (unsigned index = 0; index < sizeof(expected) / sizeof(expected[0]); ++index)
                require(strcmp(argv[index + 6], expected[index]) == 0, "argument bytes are preserved");
        }
    } else if (strcmp(mode, "environment") == 0) {
        const char *user = getenv("SUDO_USER");
        require(environment_is("DARLING_TEST_KEEP", "kept value"), "policy keeps the selected variable");
        require(getenv("DARLING_TEST_DROP") == NULL, "env_reset removes the unlisted variable");
        require(environment_is("SUDO_UID", argv[4]), "SUDO_UID identifies the invoking user");
        require(environment_is("SUDO_GID", argv[5]), "SUDO_GID identifies the invoking group");
        require(user != NULL && user[0] != 0, "SUDO_USER identifies the invoking account");
    } else if (strcmp(mode, "pipe") == 0) {
        const char expected[] = "command input\n";
        char input[sizeof(expected)] = {0};
        size_t used = 0;
        ssize_t count;
        require(!isatty(STDIN_FILENO) && !isatty(STDOUT_FILENO), "pipe execution has no terminal");
        while (used < sizeof(input)) {
            count = read(STDIN_FILENO, input + used, sizeof(input) - used);
            if (count < 0 && errno == EINTR)
                continue;
            if (count <= 0)
                break;
            used += (size_t)count;
        }
        require(used == sizeof(expected) - 1 && memcmp(input, expected, used) == 0,
            "stdin bytes and end of file reach the command");
    } else if (strcmp(mode, "pty") == 0) {
        int terminal;
        require(isatty(STDIN_FILENO) && isatty(STDOUT_FILENO) && isatty(STDERR_FILENO),
            "terminal execution supplies all three terminal descriptors");
        require(tcgetpgrp(STDIN_FILENO) == getpgrp(), "the command owns the foreground process group");
        terminal = open("/dev/tty", O_RDWR);
        require(terminal >= 0, "the controlling terminal can be opened");
        if (terminal >= 0)
            require(close(terminal) == 0, "the controlling terminal can be closed");
    } else if (strcmp(mode, "exit") != 0 && strcmp(mode, "signal") != 0 &&
        strcmp(mode, "signal-pty") != 0) {
        require(false, "case name is recognized");
    }

    if (failures != 0)
        return 1;
    if (strcmp(mode, "signal") == 0 || strcmp(mode, "signal-pty") == 0) {
        struct sigaction action = {0};
        sigset_t blocked, previous;
        action.sa_handler = receive_term;
        sigemptyset(&action.sa_mask);
        sigemptyset(&blocked);
        sigaddset(&blocked, SIGTERM);
        if (sigprocmask(SIG_BLOCK, &blocked, &previous) != 0 ||
            sigaction(SIGTERM, &action, NULL) != 0) {
            fprintf(stderr, "FAIL: command probe cannot prepare signal handling\n");
            return 1;
        }
        printf("COMMAND_SIGNAL_READY case=%s\n", mode);
        fflush(stdout);
        while (!term_received)
            sigsuspend(&previous);
        if (sigprocmask(SIG_SETMASK, &previous, NULL) != 0 || term_received != SIGTERM) {
            fprintf(stderr, "FAIL: command probe did not receive SIGTERM\n");
            return 1;
        }
    }
    printf("COMMAND_PROBE_RESULT case=%s failures=0\n", mode);
    if (strcmp(mode, "exit") == 0)
        return 37;
    if (strcmp(mode, "signal") == 0 || strcmp(mode, "signal-pty") == 0)
        return 73;
    return 0;
}
