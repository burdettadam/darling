/* Run an unchanged sudo directly and observe its command/terminal contract. */
#define _DEFAULT_SOURCE
#define _POSIX_C_SOURCE 200809L
#include "../contracts/contract-ids.h"
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <util.h>
#else
#include <pty.h>
#endif

static unsigned checks, failures;

static void check(bool passed, const char *message)
{
    ++checks;
    if (!passed)
        ++failures;
    printf("%s: %s\n", passed ? "PASS" : "FAIL", message);
}

static double now(void)
{
    struct timespec value;
    if (clock_gettime(CLOCK_MONOTONIC, &value) != 0) {
        fprintf(stderr, "FAIL: cannot read the command deadline clock\n");
        exit(1);
    }
    return value.tv_sec + value.tv_nsec / 1000000000.0;
}

static void child_error(const char *operation)
{
    dprintf(STDERR_FILENO, "FAIL: command setup %s: %s\n", operation, strerror(errno));
    _exit(125);
}

int main(int argc, char **argv)
{
    int incoming[2] = {-1, -1}, outgoing[2] = {-1, -1};
    int master = -1, slave = -1, input, output, status = 0;
    char uid[16], gid[16], origin_uid[16], origin_gid[16], marker[128];
    char captured[32768] = {0};
    size_t used = 0;
    bool pty, signal_case, child_done = false, output_done = false, signal_sent = false;
    bool timed_out = false, overflow = false;
    pid_t child;
    double deadline;
    const char *mode;

    if (argc != 6 || argv[1][0] != '/' || argv[2][0] != '/') {
        fprintf(stderr, "FAIL: usage: command-contract /SUDO /PROBE CASE UID GID\n");
        return 2;
    }
    mode = argv[3];
    if (strcmp(mode, "argv") != 0 && strcmp(mode, "environment") != 0 &&
        strcmp(mode, "pipe") != 0 && strcmp(mode, "pty") != 0 &&
        strcmp(mode, "exit") != 0 && strcmp(mode, "signal") != 0 && strcmp(mode, "signal-pty") != 0) {
        fprintf(stderr, "FAIL: unknown command case\n");
        return 2;
    }
    snprintf(uid, sizeof(uid), "#%u", id_argument(argv[4]));
    snprintf(gid, sizeof(gid), "#%u", id_argument(argv[5]));
    snprintf(origin_uid, sizeof(origin_uid), "%u", (unsigned)getuid());
    snprintf(origin_gid, sizeof(origin_gid), "%u", (unsigned)getgid());
    check(getuid() != 0 && geteuid() == getuid() && getgid() != 0 && getegid() == getgid(),
        "the direct sudo test starts as an ordinary guest user");
    if (failures)
        goto result;

    pty = strcmp(mode, "pty") == 0 || strcmp(mode, "signal-pty") == 0;
    signal_case = strcmp(mode, "signal") == 0 || strcmp(mode, "signal-pty") == 0;
    if ((pty && openpty(&master, &slave, NULL, NULL, NULL) != 0) ||
        (!pty && (pipe(incoming) != 0 || pipe(outgoing) != 0))) {
        check(false, "the command's descriptors can be created");
        goto close_all;
    }
    fflush(stdout);
    child = fork();
    if (child < 0) {
        check(false, "the command process can be created");
        goto close_all;
    }
    if (child == 0) {
        char *command[] = {argv[1], "-n", "-u", uid, "-g", gid, "--", argv[2],
            argv[3], argv[4], argv[5], origin_uid, origin_gid,
            NULL, NULL, NULL, NULL, NULL, NULL, NULL};
        if (pty) {
            close(master);
            if (setsid() < 0 || ioctl(slave, TIOCSCTTY, 0) < 0)
                child_error("controlling terminal");
            input = output = slave;
        } else {
            close(incoming[1]);
            close(outgoing[0]);
            if (setsid() < 0)
                child_error("session without a controlling terminal");
            input = incoming[0];
            output = outgoing[1];
        }
        if (dup2(input, STDIN_FILENO) < 0 || dup2(output, STDOUT_FILENO) < 0 ||
            dup2(output, STDERR_FILENO) < 0)
            child_error("standard descriptors");
        if (input > STDERR_FILENO)
            close(input);
        if (output != input && output > STDERR_FILENO)
            close(output);
        if (setenv("DARLING_TEST_KEEP", "kept value", 1) != 0 ||
            setenv("DARLING_TEST_DROP", "must disappear", 1) != 0)
            child_error("input environment");
        if (strcmp(mode, "argv") == 0) {
            char *arguments[] = {"", "two words", "-literal", "semi;colon", "$(literal)", "line\nbreak"};
            for (unsigned index = 0; index < sizeof(arguments) / sizeof(arguments[0]); ++index)
                command[13 + index] = arguments[index];
        }
        execv(command[0], command);
        child_error("execv");
    }

    if (pty) {
        close(slave);
        slave = -1;
        output = master;
    } else {
        ssize_t written = 0;
        close(incoming[0]);
        incoming[0] = -1;
        close(outgoing[1]);
        outgoing[1] = -1;
        output = outgoing[0];
        /* A failed child must report EPIPE, not terminate this test via SIGPIPE. */
        signal(SIGPIPE, SIG_IGN);
        if (strcmp(mode, "pipe") == 0) {
            const char payload[] = "command input\n";
            do {
                written = write(incoming[1], payload, sizeof(payload) - 1);
            } while (written < 0 && errno == EINTR);
            check(written == (ssize_t)(sizeof(payload) - 1), "the pipe input is delivered");
        }
        close(incoming[1]);
        incoming[1] = -1;
    }
    deadline = now() + 12;
    while (!child_done || !output_done) {
        struct pollfd descriptor = {output, POLLIN | POLLHUP, 0};
        pid_t waited;
        if (now() >= deadline) {
            timed_out = true;
            break;
        }
        if (!child_done) {
            do {
                waited = waitpid(child, &status, WNOHANG);
            } while (waited < 0 && errno == EINTR);
            if (waited == child)
                child_done = true;
            else if (waited < 0) {
                check(false, "the sudo process can be reaped");
                break;
            }
        }
        if (output_done) {
            poll(NULL, 0, 20);
            continue;
        }
        int polled = poll(&descriptor, 1, 50);
        if (polled < 0 && errno == EINTR)
            continue;
        if (polled < 0 || (descriptor.revents & POLLNVAL)) {
            check(false, "the command output can be polled");
            break;
        }
        if (polled > 0) {
            char block[1024];
            ssize_t count = read(output, block, sizeof(block));
            if (count > 0) {
                if ((size_t)count > sizeof(captured) - 1 - used) {
                    overflow = true;
                    break;
                }
                memcpy(captured + used, block, (size_t)count);
                used += (size_t)count;
                captured[used] = 0;
            } else if (count == 0 || (count < 0 && pty && errno == EIO)) {
                output_done = true;
            } else if (errno != EINTR) {
                check(false, "the command output can be read");
                break;
            }
        }
        if (signal_case && !signal_sent && strstr(captured, "COMMAND_SIGNAL_READY") != NULL) {
            check(kill(child, SIGTERM) == 0, "SIGTERM is sent to the sudo parent");
            signal_sent = true;
        }
    }
    if (!child_done) {
        kill(child, SIGKILL);
        /* This is the child/process group created by this test, never a host pattern. */
        kill(-child, SIGKILL);
        while (waitpid(child, &status, 0) < 0 && errno == EINTR) {}
    }
    printf("Command output (%zu bytes):\n%s", used, captured);
    if (used && captured[used - 1] != '\n')
        putchar('\n');
    check(!timed_out, "the command completes before the deadline");
    check(!overflow, "the command output fits the bounded receipt");
    check(child_done, "sudo completed and was reaped normally");
    check(WIFEXITED(status) && WEXITSTATUS(status) ==
        (signal_case ? 73 : (strcmp(mode, "exit") == 0 ? 37 : 0)),
        "sudo preserves the expected command exit status");
    if (signal_case)
        check(signal_sent, "the command reached its signal-receive phase");
    snprintf(marker, sizeof(marker), "COMMAND_PROBE_RESULT case=%s failures=0", mode);
    check(strstr(captured, marker) != NULL && strstr(captured, "FAIL:") == NULL,
        "the selected command completed all observable checks");

close_all:
    if (master >= 0) close(master);
    if (slave >= 0) close(slave);
    for (unsigned index = 0; index != 2; ++index) {
        if (incoming[index] >= 0) close(incoming[index]);
        if (outgoing[index] >= 0) close(outgoing[index]);
    }
result:
    printf("COMMAND_CONTRACT_RESULT case=%s checks=%u failures=%u\n", mode, checks, failures);
    return failures ? 1 : 0;
}
