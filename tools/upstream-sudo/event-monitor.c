/*
 * Monitor regression. Build with the configured sudo source and
 * libsudo_util, using section GC to omit the command and policy paths.
 * Include the source to exercise its private callbacks without editing it.
 *
 * From this directory with SUDO_SRC and SUDO_HOST_BUILD pointing to the
 * pinned source and a native --disable-poll --disable-shared build:
 *
 *   cc -O1 -ffunction-sections -fdata-sections -Wl,--gc-sections \
 *     -I"$SUDO_SRC/include" -I"$SUDO_HOST_BUILD" -I"$SUDO_HOST_BUILD/src" \
 *     -I"$SUDO_SRC/src" -I"$SUDO_SRC/lib/util" event-monitor.c \
 *     "$SUDO_HOST_BUILD/lib/util/.libs/libsudo_util.a" -lutil -ldl -lcrypto \
 *     -o event-monitor
 *   timeout -s KILL 5 ./event-monitor
 *
 * Run unprivileged. Each child targets this probe via /proc/self/exe
 * on Linux or its dyld executable path on Darwin.
 * The retry belongs to the test child. The monitor sends its PID and
 * final outcome to sudo's PTY parent callback in the same test process.
 * This host test has no managed guest cancellation.
 */
#include <config.h>
#include "exec_monitor.c"
#include "exec_pty.c"

#ifdef __APPLE__
#include <limits.h>
#include <mach-o/dyld.h>
static char probe_path[PATH_MAX];
#else
static char probe_path[] = "/proc/self/exe";
#endif

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL line %d, %s\n", __LINE__, #expr); \
    exit(1); \
} } while (0)

/* No controlling terminal or command teardown. */
int io_fds[6];
void
terminate_command(pid_t pid, bool group)
{
    (void)pid;
    (void)group;
    abort();
}

enum scenario { REPORT_ERROR, DIRECT_EXIT, RETRY, CALLER_ERROR, CALLER_RETRY };

/* Stopped jobs, tracing, plugins and I/O scheduling are outside these cases. */
int exec_ptrace_seize(pid_t child) { abort(); }
int sudo_sigaction(int signo, struct sigaction *sa, struct sigaction *osa) { abort(); }
void log_suspend(void *v, int signo) { abort(); }
void log_winchange(struct exec_closure *ec, unsigned int rows, unsigned int cols) { abort(); }
void add_io_events(struct exec_closure *ec) { abort(); }
void del_io_events(bool nonblocking) { abort(); }

static void
init_parent(struct exec_closure *ec, int fd, struct command_details *details, struct command_status *received)
{
    struct user_details user = { 0 };

    init_exec_closure(ec, received, details, &user, getpid(), getpgrp());
    ec->evbase = sudo_ev_base_alloc();
    CHECK(ec->evbase != NULL);
    ec->backchannel_event = sudo_ev_alloc(fd, SUDO_EV_READ | SUDO_EV_PERSIST,
        backchannel_cb, ec);
    CHECK(ec->backchannel_event != NULL);
    CHECK(sudo_ev_add(ec->evbase, ec->backchannel_event, NULL, false) == 0);
}

static void
receive_status(struct exec_closure *ec, pid_t child, bool expect_break)
{
    CHECK(sudo_ev_dispatch(ec->evbase) == 0);
    CHECK(ec->cmnd_pid == child);
    CHECK(sudo_ev_got_exit(ec->evbase) == !expect_break);
    CHECK(sudo_ev_got_break(ec->evbase) == expect_break);
    sudo_ev_free(ec->backchannel_event);
    sudo_ev_base_free(ec->evbase);
}

struct observation {
    pid_t pid;
    int error;
};

static void
observe(int error)
{
    const struct observation record = { getpid(), error };

    if (write(STDOUT_FILENO, &record, sizeof(record)) != sizeof(record))
        _exit(3);
}

/* A stream can deliver a single observation in several reads. */
static bool
read_evidence(int fd, void *buf, size_t len)
{
    char *p = buf;
    while (len != 0) {
        ssize_t n = read(fd, p, len);
        if (n == -1 && errno == EINTR)
            continue;
        if (n <= 0)
            return false;
        p += n;
        len -= (size_t)n;
    }
    return true;
}

static bool
replacement_ready(int fd, enum scenario scenario, pid_t child)
{
    if (scenario == CALLER_RETRY) {
        char ready;
        return read_evidence(fd, &ready, 1) && ready == 'D';
    }
    struct observation before, after;
    return read_evidence(fd, &before, sizeof(before)) &&
        read_evidence(fd, &after, sizeof(after)) &&
        before.pid == child && before.error == E2BIG &&
        after.pid == child && after.error == 0;
}

/* Only the replacement joins this group. Never signal the invoking group. */
void
monitor_replacement(int fd)
{
    sigset_t blocked;
    char step;
    alarm(4);
    CHECK(setpgid(0, 0) == 0 && getpgrp() == getpid());
    CHECK(sigemptyset(&blocked) == 0 && sigaddset(&blocked, SIGUSR1) == 0 &&
        sigaddset(&blocked, SIGUSR2) == 0 && sigprocmask(SIG_BLOCK, &blocked, NULL) == 0);
    CHECK(signal(SIGUSR1, SIG_DFL) != SIG_ERR && signal(SIGUSR2, SIG_DFL) != SIG_ERR);
#ifdef DARLING_TEST_SUDO_MONITOR
    CHECK(write(fd, "D", 1) == 1);
#else
    observe(0);
#endif
    for (int i = 0; i < 2; i++) {
        int signo = 0;
        CHECK(read(STDIN_FILENO, &step, 1) == 1 && step == 'S');
        CHECK(sigwait(&blocked, &signo) == 0);
        CHECK(write(fd, &signo, sizeof(signo)) == sizeof(signo));
    }
    CHECK(read(STDIN_FILENO, &step, 1) == 1 && step == 'Q');
}

static bool
forward_signals(struct monitor_closure *mc, struct exec_closure *ec, int parent, int evidence)
{
    const int signals[] = { SIGUSR2, SIGUSR1 };
    bool ok = true;

    CHECK(mc->cmnd_pid > 1 && mc->cmnd_pid != getpgrp() &&
        getpgid(mc->cmnd_pid) == mc->cmnd_pid);
    /* Consume the PID before any stop or exit status on this channel. */
    CHECK(sudo_ev_loop(ec->evbase, SUDO_EVLOOP_ONCE) == 0);
    CHECK(ec->cmnd_pid == mc->cmnd_pid && TAILQ_EMPTY(&monitor_messages));
    ec->fwdchannel_event = sudo_ev_alloc(parent, SUDO_EV_WRITE, fwdchannel_cb, ec);
    mc->backchannel_event = sudo_ev_alloc(mc->backchannel, SUDO_EV_READ | SUDO_EV_PERSIST,
        mon_backchannel_cb, mc);
    CHECK(ec->fwdchannel_event && mc->backchannel_event);
    CHECK(sudo_ev_add(mc->evbase, mc->backchannel_event, NULL, false) == 0);
    schedule_signal(ec, signals[0]);
    schedule_signal(ec, signals[1]);
    CHECK(sudo_ev_loop(ec->evbase, SUDO_EVLOOP_ONCE) == 0);
    CHECK(TAILQ_EMPTY(&monitor_messages) && ec->cstat->type == CMD_INVALID);
    for (int i = 0; i < 2; i++) {
        int delivered;
        if (sudo_ev_loop(mc->evbase, SUDO_EVLOOP_ONCE | SUDO_EVLOOP_NONBLOCK) != 0 ||
                mc->cstat->type != CMD_INVALID || write(evidence, "S", 1) != 1 ||
                !read_evidence(evidence, &delivered, sizeof(delivered)) || delivered != signals[i]) {
            ok = false;
            break;
        }
    }
    sudo_ev_free(mc->backchannel_event);
    mc->backchannel_event = NULL;
    sudo_ev_free(ec->fwdchannel_event);
    ec->fwdchannel_event = NULL;
    return ok;
}

static void
run_case(enum scenario scenario, char *large, int (*caller)(int, bool))
{
    struct command_details details = { .command = probe_path };
    struct command_status status = { CMD_INVALID, 0 }, received = { CMD_INVALID, 0 };
    struct exec_closure ec;
    struct monitor_closure mc;
    const bool retry = scenario == RETRY || scenario == CALLER_RETRY;
    const bool report = scenario == REPORT_ERROR || scenario == CALLER_ERROR;
    int channel[2], errors[2], evidence[2];
    bool rollback_verified = false, eof_while_live = false, error_exit_verified = false;
    bool forwarded = false;
    pid_t child;

    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, channel) == 0);
    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, errors) == 0);
    CHECK(fcntl(errors[1], F_SETFD, FD_CLOEXEC) == 0);
    init_exec_closure_monitor(&mc, &details, &status, channel[0]);
    mc.evbase = sudo_ev_base_alloc();
    CHECK(mc.evbase != NULL);
    mc.errsock_event = sudo_ev_alloc(errors[0], SUDO_EV_READ | SUDO_EV_PERSIST,
        mon_errsock_cb, &mc);
    mc.sigchld_event = sudo_ev_alloc(SIGCHLD, SUDO_EV_SIGINFO, mon_signal_cb, &mc);
    CHECK(mc.errsock_event && mc.sigchld_event);
    CHECK(sudo_ev_add(mc.evbase, mc.errsock_event, NULL, false) == 0);
    CHECK(sudo_ev_add(mc.evbase, mc.sigchld_event, NULL, false) == 0);

    if (retry)
        CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, evidence) == 0);
    child = fork();
    CHECK(child != -1);
    if (child == 0) {
        char *args[] = { "event-monitor", scenario == DIRECT_EXIT ? "--child" : large, NULL };
        char *env[] = { NULL };
        int error;

        close(channel[0]);
        close(channel[1]);
        close(errors[0]);
        if (retry) {
            close(evidence[0]);
            if (dup2(evidence[1], STDIN_FILENO) == -1 ||
                    (scenario == RETRY && dup2(evidence[1], STDOUT_FILENO) == -1))
                _exit(4);
            close(evidence[1]);
        }
        if (scenario == CALLER_RETRY) {
            /* Only the replacement image may report success. */
            caller(errors[1], false);
            _exit(6);
        }
        if (scenario == CALLER_ERROR) {
            char start;
            if (recv(errors[1], &start, 1, 0) != 1 || start != '\0')
                _exit(7);
            error = caller(errors[1], true);
        } else {
            execve(probe_path, args, env);
            error = errno;
        }
        if (scenario == RETRY && error == E2BIG) {
            /* The failed exec must leave the monitor's error socket live.
             * A successful replacement closes it without sending errno. */
            if (fcntl(errors[1], F_GETFD) != FD_CLOEXEC)
                _exit(5);
            observe(error);
            args[1] = "--retried";
            execve(probe_path, args, env);
            error = errno;
        }
        if (send(errors[1], &error, sizeof(error), 0) != sizeof(error))
            _exit(2);
        _exit(1);
    }
    mc.cmnd_pid = child;
    init_parent(&ec, channel[1], &details, &received);
    struct command_status announced = { CMD_PID, child };
    CHECK(send_status(channel[0], &announced) == sizeof(announced));
    CHECK(announced.type == CMD_INVALID);
    CHECK(close(errors[1]) == 0);
#ifdef DARLING_TEST_SUDO_MONITOR
    if (scenario == CALLER_ERROR) {
        /* Queue both events. Leave the actual reap to sudo, and require
         * the native errno to take precedence over the child's exit. */
        siginfo_t info = { 0 };
        int rc;
        CHECK(send(errors[0], "", 1, 0) == 1);
        do {
            rc = waitid(P_PID, child, &info, WEXITED | WNOWAIT);
        } while (rc == -1 && errno == EINTR);
        error_exit_verified = rc == 0 && info.si_pid == child &&
            info.si_code == CLD_EXITED && info.si_status == 1;
    }
#endif
    if (retry) {
        CHECK(close(evidence[1]) == 0);
        if (scenario == CALLER_RETRY) {
            /* The caller has rolled back E2BIG and retired the attempt.
             * Require an open, empty socket before allowing another exec. */
            char stage;
            rollback_verified = read_evidence(evidence[0], &stage, 1) && stage == 'C' &&
                sudo_ev_pending(mc.errsock_event, SUDO_EV_READ, NULL) &&
                recv(errors[0], &stage, 1, MSG_PEEK | MSG_DONTWAIT) == -1 &&
                (errno == EAGAIN || errno == EWOULDBLOCK) &&
                write(evidence[0], "R", 1) == 1;
        }
        bool ready = (scenario != CALLER_RETRY || rollback_verified) &&
            replacement_ready(evidence[0], scenario, child);
        /* Let sudo process EOF while the replacement waits for release.
         * Otherwise exit itself could close a leaked writer. */
        if (ready) {
            CHECK(sudo_ev_loop(mc.evbase, SUDO_EVLOOP_ONCE | SUDO_EVLOOP_NONBLOCK) == 0);
            eof_while_live = !sudo_ev_pending(mc.errsock_event, SUDO_EV_READ, NULL) &&
                fcntl(errors[0], F_GETFD) == -1 && errno == EBADF &&
                status.type == CMD_INVALID && mc.cmnd_pid == child &&
                waitpid(child, NULL, WNOHANG) == 0;
            if (eof_while_live)
                forwarded = forward_signals(&mc, &ec, channel[1], evidence[0]);
        }
        if (forwarded) {
            CHECK(write(evidence[0], "Q", 1) == 1);
        } else {
            /* Fail the release but let the monitor reap the child. */
            CHECK(shutdown(evidence[0], SHUT_WR) == 0);
        }
    }
    CHECK(sudo_ev_dispatch(mc.evbase) == 0);
    CHECK(mc.cmnd_pid == -1 && waitpid(child, NULL, WNOHANG) == -1 && errno == ECHILD);
    if (scenario == CALLER_ERROR)
        CHECK(error_exit_verified);
    if (scenario == CALLER_RETRY)
        CHECK(rollback_verified);
    if (retry)
        CHECK(eof_while_live && forwarded);
    CHECK(!sudo_ev_pending(mc.errsock_event, SUDO_EV_READ, NULL));
    CHECK(send_status(channel[0], &status) == sizeof(status));
    CHECK(status.type == CMD_INVALID);
    receive_status(&ec, child, report);
    if (report) {
        CHECK(received.type == CMD_ERRNO && received.val == E2BIG);
    } else {
        CHECK(received.type == CMD_WSTATUS && WIFEXITED(received.val));
        if (scenario == CALLER_RETRY)
            CHECK(WEXITSTATUS(received.val) == 0);
        else
            CHECK(WEXITSTATUS(received.val) == 37);
    }
    if (retry) {
        char extra;
        CHECK(read(evidence[0], &extra, 1) == 0);
        CHECK(close(evidence[0]) == 0);
    }
    sudo_ev_free(mc.sigchld_event);
    sudo_ev_free(mc.errsock_event);
    sudo_ev_base_free(mc.evbase);
    CHECK(close(channel[0]) == 0);
    CHECK(close(channel[1]) == 0);
}

#ifdef DARLING_TEST_SUDO_MONITOR
int
run_sudo_monitor(int (*caller)(int, bool))
{
    run_case(CALLER_ERROR, NULL, caller);
    puts("PASS sudo parent received XNU E2BIG despite queued child exit");
    run_case(CALLER_RETRY, NULL, caller);
    puts("PASS sudo monitor observed an open, empty error socket after cancellation");
    puts("PASS sudo monitor observed error socket EOF before replacement exit");
    puts("PASS sudo monitor forwarded both queued signals to the replacement group");
    puts("PASS sudo monitor reaped the XNU retry child with exit 0");
    return 0;
}
#else
static void
check_lost_monitor(void)
{
    struct command_details details = { .command = probe_path };
    struct command_status announced = { CMD_PID, getpid() };
    int channel[2];

    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, channel) == 0);
    CHECK(send_status(channel[0], &announced) == sizeof(announced));
    CHECK(close(channel[0]) == 0);
    struct exec_closure ec;
    struct command_status received = { CMD_INVALID, 0 };
    init_parent(&ec, channel[1], &details, &received);
    receive_status(&ec, getpid(), false);
    CHECK(received.type == CMD_ERRNO && received.val == ECONNRESET);
    CHECK(close(channel[1]) == 0);
}

int
main(int argc, char **argv)
{
    long limit;
    char *large;

    if (argc == 2 && strcmp(argv[1], "--retried") == 0) {
        monitor_replacement(STDOUT_FILENO);
        return 37;
    }
    if (argc != 1)
        return argc == 2 && strcmp(argv[1], "--child") == 0 ? 37 : 2;

#ifdef __APPLE__
    uint32_t size = sizeof(probe_path);
    CHECK(_NSGetExecutablePath(probe_path, &size) == 0 && probe_path[0] == '/');
#endif
    limit = sysconf(_SC_ARG_MAX);
    CHECK(limit > 0);
    large = malloc((size_t)limit + 1);
    CHECK(large != NULL);
    memset(large, 'x', (size_t)limit);
    large[limit] = '\0';
    run_case(REPORT_ERROR, large, NULL);
    run_case(DIRECT_EXIT, NULL, NULL);
    run_case(RETRY, large, NULL);
    check_lost_monitor();
    free(large);
    puts("PASS sudo parent received PID, E2BIG, direct and retry exits, and detected monitor EOF");
    return 0;
}
#endif
