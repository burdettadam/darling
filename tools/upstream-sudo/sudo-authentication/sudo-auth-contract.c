/* Actual sudo authentication, ordinary caller entry and observable PAM cleanup. */
#define _DEFAULT_SOURCE
#define _POSIX_C_SOURCE 200809L
#ifndef _DARWIN_C_SOURCE
#define _DARWIN_C_SOURCE 1
#endif
#include "auth-common.h"
#include <grp.h>
#include <poll.h>
#include <pwd.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#ifdef __APPLE__
#include <util.h>
#else
#include <pty.h>
#endif

#define AUTH_PROMPT "DARLING_SUDO_AUTH_PASSWORD:"

struct caller_receipt {
    uint32_t magic, uid, euid, gid, egid, group;
};

static double monotime(void)
{
    struct timespec value;
    if (clock_gettime(CLOCK_MONOTONIC, &value) != 0)
        return -1;
    return value.tv_sec + value.tv_nsec / 1000000000.0;
}

static _Noreturn void child_failure(const char *operation)
{
    /* Operations are fixed labels, never a password or a module message. */
    dprintf(STDERR_FILENO, "SUDO_AUTH_SETUP_FAILURE operation=%s errno=%d\n", operation, errno);
    _exit(125);
}

static unsigned occurrences(const char *text, const char *needle)
{
    unsigned result = 0;
    while ((text = strstr(text, needle)) != NULL) {
        ++result;
        text += strlen(needle);
    }
    return result;
}

static void attempt(const char *sudo_path, const char *probe, const char *phase,
    uid_t caller_uid, gid_t caller_gid, const char *password,
    const char *correct, const char *wrong, bool success, bool unknown)
{
    int master = -1, slave = -1, channel[2] = {-1, -1}, status = 0;
    char terminal[128] = {0}, captured[32768] = {0};
    size_t used = 0;
    struct utmpx before = {0}, opened = {0}, after = {0};
    struct caller_receipt receipt = {0};
    bool child_done = false, output_done = false, sent = false, released = false;
    bool opened_valid = false, timed_out = false, io_failed = false, secret_visible = false;
    unsigned prompt_count = 0;
    ssize_t receipt_bytes = 0;
    pid_t child = -1;
    double deadline;

    printf("SUDO_AUTH_ATTEMPT phase=%s caller_uid=%u\n", phase, (unsigned)caller_uid);
    if (openpty(&master, &slave, NULL, NULL, NULL) != 0 || pipe(channel) != 0 ||
        fcntl(channel[1], F_SETFD, FD_CLOEXEC) != 0 ||
        fcntl(channel[0], F_SETFL, O_NONBLOCK) != 0 ||
        ttyname_r(slave, terminal, sizeof(terminal)) != 0 ||
        strlen(terminal) >= sizeof(before.ut_line)) {
        auth_check(false, "the authentication terminal and identity receipt can be prepared");
        goto finish;
    }
    auth_check(!auth_accounting(terminal, &before),
        "the new authentication terminal has no preexisting active session");
    if (before.ut_type != 0)
        goto finish;
    fflush(stdout);
    child = fork();
    if (child < 0) {
        auth_check(false, "the ordinary caller can be created");
        goto finish;
    }
    if (child == 0) {
        char uid[16], gid[16], pid[16];
        gid_t actual_group;
        char *arguments[] = {(char *)sudo_path, "-k", "-p", AUTH_PROMPT,
            "-u", "#0", "-g", "#0", "--", (char *)probe, uid, gid, terminal, pid, NULL};
        char *environment[] = {"PATH=/usr/bin:/bin:/usr/sbin:/sbin", "LC_ALL=C", "TERM=dumb", NULL};
        /* These arrays belong to main; discard only this fork's private copies. */
        auth_erase((void *)correct, 513);
        auth_erase((void *)wrong, 513);
        close(master);
        close(channel[0]);
        if (setsid() < 0 || ioctl(slave, TIOCSCTTY, 0) < 0 ||
            tcsetpgrp(slave, getpgrp()) < 0)
            child_failure("controlling-terminal");
        for (int descriptor = 0; descriptor <= 2; ++descriptor) {
            if (dup2(slave, descriptor) < 0)
                child_failure("standard-descriptors");
        }
        if (slave > STDERR_FILENO)
            close(slave);
        snprintf(uid, sizeof(uid), "%u", (unsigned)caller_uid);
        snprintf(gid, sizeof(gid), "%u", (unsigned)caller_gid);
        snprintf(pid, sizeof(pid), "%u", (unsigned)getpid());
        /* Privilege is used only to construct the disposable ordinary caller. */
        if (setgroups(1, &caller_gid) != 0 || setgid(caller_gid) != 0 || setuid(caller_uid) != 0)
            child_failure("permanent-caller-drop");
        errno = 0;
        if (setuid(0) != -1 || errno != EPERM)
            child_failure("root-cannot-be-regained");
        if (getuid() != caller_uid || geteuid() != caller_uid ||
            getgid() != caller_gid || getegid() != caller_gid ||
            getgroups(1, &actual_group) != 1 || actual_group != caller_gid)
            child_failure("ordinary-caller-identities");
        receipt = (struct caller_receipt){0x41555448, getuid(), geteuid(), getgid(), getegid(), actual_group};
        if (write(channel[1], &receipt, sizeof(receipt)) != (ssize_t)sizeof(receipt))
            child_failure("caller-receipt");
        auth_erase(captured, sizeof(captured));
        execve(sudo_path, arguments, environment);
        child_failure("exec-unchanged-sudo");
    }
    close(channel[1]);
    channel[1] = -1;
    deadline = monotime();
    if (deadline < 0) {
        io_failed = true;
        goto reap;
    }
    deadline += 15;
    while (!child_done || !output_done) {
        struct pollfd descriptor = {master, POLLIN | POLLHUP, 0};
        double current = monotime();
        if (current < 0) {
            io_failed = true;
            break;
        }
        if (current >= deadline) {
            timed_out = true;
            break;
        }
        if (!child_done) {
            pid_t waited = waitpid(child, &status, WNOHANG);
            if (waited == child) {
                child_done = true;
                if (slave >= 0) {
                    close(slave);
                    slave = -1;
                }
            } else if (waited < 0 && errno != EINTR) {
                io_failed = true;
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
            io_failed = true;
            break;
        }
        if (polled > 0) {
            char block[1024];
            ssize_t count = read(master, block, sizeof(block));
            if (count > 0) {
                if ((size_t)count > sizeof(captured) - 1 - used ||
                    memchr(block, 0, (size_t)count) != NULL) {
                    auth_erase(block, sizeof(block));
                    io_failed = true;
                    break;
                }
                memcpy(captured + used, block, (size_t)count);
                used += (size_t)count;
                captured[used] = 0;
            } else if (count == 0 || (count < 0 && errno == EIO)) {
                output_done = true;
            } else if (errno != EINTR) {
                io_failed = true;
            }
            auth_erase(block, sizeof(block));
        }
        if (io_failed)
            break;
        prompt_count = occurrences(captured, AUTH_PROMPT);
        if (prompt_count > 1 || (unknown && prompt_count)) {
            io_failed = true;
            break;
        }
        if (prompt_count == 1 && !sent) {
            struct termios attributes;
            char input[514];
            size_t length = strlen(password);
            if (slave < 0 || tcgetattr(slave, &attributes) != 0 ||
                (attributes.c_lflag & (ECHO | ECHONL)) != 0) {
                io_failed = true;
                break;
            }
            memcpy(input, password, length);
            input[length++] = '\n';
            ssize_t written;
            do {
                written = write(master, input, length);
            } while (written < 0 && errno == EINTR);
            auth_erase(input, sizeof(input));
            if (written != (ssize_t)length) {
                io_failed = true;
                break;
            }
            sent = true;
        }
        secret_visible = strstr(captured, correct) != NULL || strstr(captured, wrong) != NULL;
        if (secret_visible) {
            io_failed = true;
            break;
        }
        if (!released && strstr(captured, "SUDO_AUTH_COMMAND_READY") != NULL) {
            opened_valid = auth_accounting(terminal, &opened) && auth_root_session(&opened, child);
            auth_check(opened_valid, "the observer sees the real root session while sudo's command is running");
            const char proceed[] = "continue\n";
            if (write(master, proceed, sizeof(proceed) - 1) != (ssize_t)(sizeof(proceed) - 1)) {
                io_failed = true;
                break;
            }
            released = true;
        }
    }
reap:
    if (!child_done) {
        kill(child, SIGKILL);
        kill(-child, SIGKILL); /* Only the session created by this attempt. */
        while (waitpid(child, &status, 0) < 0 && errno == EINTR) {}
    }
    /* A broken exec path may retain a writer; lack of a complete receipt fails
     * immediately instead of extending the attempt past its deadline. */
    do {
        receipt_bytes = read(channel[0], &receipt, sizeof(receipt));
    } while (receipt_bytes < 0 && errno == EINTR);
    auth_check(receipt_bytes == (ssize_t)sizeof(receipt) && receipt.magic == 0x41555448 &&
        receipt.uid == caller_uid && receipt.euid == caller_uid && receipt.gid == caller_gid &&
        receipt.egid == caller_gid && receipt.group == caller_gid,
        "immediately before exec the child had only the requested ordinary identities");
    auth_check(child_done && WIFEXITED(status) && WEXITSTATUS(status) == (success ? 0 : 1),
        "unchanged sudo returned the expected authentication result");
    auth_check(!timed_out && !io_failed, "the bounded password conversation completed without transport errors");
    auth_check(!secret_visible, "the terminal did not echo a fixture password");
    auth_check(prompt_count == (unknown ? 0U : 1U) && sent == !unknown,
        "sudo performed exactly the expected password conversation");
    if (success) {
        unsigned probe_checks = 0, probe_failures = 1;
        const char *marker = strstr(captured, "SUDO_AUTH_PROBE_RESULT");
        bool probe_passed = marker != NULL && sscanf(marker,
            "SUDO_AUTH_PROBE_RESULT checks=%u failures=%u", &probe_checks, &probe_failures) == 2 &&
            probe_checks > 0 && probe_failures == 0;
        auth_check(released && opened_valid && probe_passed && strstr(captured, "FAIL:") == NULL,
            "the authenticated command passed its identity and active-session checks");
        auth_check(opened_valid && auth_dead_accounting(&opened),
            "after sudo exits its opened PAM session is recorded as dead");
    } else {
        auth_check(!released && strstr(captured, "SUDO_AUTH_PROBE_RESULT") == NULL,
            "a rejected authentication never executes the command");
        auth_check(strstr(captured, unknown ? "you do not exist in the passwd database" :
            "1 incorrect password attempt") != NULL,
            unknown ? "sudo explicitly rejects the absent invoking account before PAM" :
            "sudo explicitly reports password rejection, not an unrelated backend error");
    }
    auth_check(!auth_accounting(terminal, &after),
        "no active PAM session remains on the fixture terminal after sudo exits");
    /* Never print captured terminal data; even a broken echo path stays private. */
    printf("SUDO_AUTH_OBSERVATION phase=%s prompts=%u replied=%u command=%u session_open=%u exit=%d bytes=%zu\n",
        phase, prompt_count, (unsigned)sent, (unsigned)released, (unsigned)opened_valid,
        child_done && WIFEXITED(status) ? WEXITSTATUS(status) : -1, used);
finish:
    auth_erase(captured, sizeof(captured));
    if (master >= 0) close(master);
    if (slave >= 0) close(slave);
    if (channel[0] >= 0) close(channel[0]);
    if (channel[1] >= 0) close(channel[1]);
}

int main(int argc, char **argv)
{
    char correct[513] = {0}, wrong[513] = {0}, locked[128];
    const char *mode;
    uid_t uid, unknown_uid;
    gid_t gid;
    struct passwd *record;

    if (argc != 10 || argv[1][0] != '/' || argv[2][0] != '/' ||
        strncmp(argv[4], "darling-sudo-test-", 17) != 0 || strlen(argv[4]) <= 17 || strlen(argv[4]) > 24 ||
        strcmp(argv[8], "/opt/darling-pam-contracts/correct-password") != 0 ||
        strcmp(argv[9], "/opt/darling-pam-contracts/wrong-password") != 0) {
        fprintf(stderr, "FAIL: usage: sudo-auth-contract /SUDO /PROBE CASE USER UID GID UNKNOWN_UID CORRECT_FILE WRONG_FILE\n");
        return 2;
    }
    mode = argv[3];
    if (strcmp(mode, "correct-password") != 0 && strcmp(mode, "wrong-password") != 0 &&
        strcmp(mode, "unknown-account") != 0 && strcmp(mode, "locked-account") != 0 && strcmp(mode, "session-close") != 0) {
        fprintf(stderr, "FAIL: unsupported sudo authentication case\n");
        return 2;
    }
    uid = id_argument(argv[5]);
    gid = id_argument(argv[6]);
    unknown_uid = id_argument(argv[7]);
    auth_check(getuid() != 0 && geteuid() == 0,
        "the fixture enters through the separately validated ordinary-to-root guest set-ID path");
    auth_check(uid >= 1000 && uid < UINT32_MAX - 3 && gid >= 1000 && unknown_uid == uid + 3,
        "the three fixture users and reserved absent caller have ordinary distinct identities");
    if (auth_failures)
        goto result;
    auth_check(auth_read_secret(argv[8], correct) && auth_read_secret(argv[9], wrong) && strcmp(correct, wrong) != 0,
        "different private fixture passwords are available before the caller drop");
    record = getpwnam(argv[4]);
    auth_check(record != NULL && record->pw_uid == uid && record->pw_gid == gid,
        "the valid caller resolves through the guest account backend");
    snprintf(locked, sizeof(locked), "%s-locked", argv[4]);
    record = getpwnam(locked);
    auth_check(record != NULL && record->pw_uid == uid + 1 && record->pw_gid == gid &&
        record->pw_passwd != NULL && strcmp(record->pw_passwd, "*") == 0,
        "the locked caller has the staged unavailable-password marker");
    auth_check(getpwuid(unknown_uid) == NULL, "the reserved unknown caller has no guest account record");
    if (auth_failures)
        goto result;

    /* Every rejection requires an actual successful authenticated command first. */
    attempt(argv[1], argv[2], "positive-control", uid, gid, correct, correct, wrong, true, false);
    if (strcmp(mode, "wrong-password") == 0)
        attempt(argv[1], argv[2], mode, uid, gid, wrong, correct, wrong, false, false);
    else if (strcmp(mode, "locked-account") == 0)
        attempt(argv[1], argv[2], mode, uid + 1, gid, correct, correct, wrong, false, false);
    else if (strcmp(mode, "unknown-account") == 0)
        attempt(argv[1], argv[2], mode, unknown_uid, gid, correct, correct, wrong, false, true);
result:
    auth_erase(correct, sizeof(correct));
    auth_erase(wrong, sizeof(wrong));
    printf("SUDO_AUTH_CONTRACT_RESULT case=%s checks=%u failures=%u\n", mode, auth_checks, auth_failures);
    return auth_failures ? 1 : 0;
}
