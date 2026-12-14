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

/* No controlling terminal, process group management or command teardown. */
int io_fds[6];
void
terminate_command(pid_t pid, bool group)
{
    (void)pid;
    (void)group;
    abort();
}

enum scenario { REPORT_ERROR, DIRECT_EXIT, RETRY, CALLER_RETRY };

/* Stopped jobs, tracing, plugins and I/O scheduling are outside these cases. */
int exec_ptrace_seize(pid_t child) { abort(); }
int sudo_sigaction(int signo, struct sigaction *sa, struct sigaction *osa) { abort(); }
void log_suspend(void *v, int signo) { abort(); }
void log_winchange(struct exec_closure *ec, unsigned int rows, unsigned int cols) { abort(); }
void add_io_events(struct exec_closure *ec) { abort(); }
void del_io_events(bool nonblocking) { abort(); }

static struct command_status
receive_status(int fd, struct command_details *details, pid_t child, bool expect_break)
{
    struct exec_closure ec;
    struct user_details user = { 0 };
    struct command_status received = { CMD_INVALID, 0 };

    init_exec_closure(&ec, &received, details, &user, getpid(), getpgrp());
    ec.evbase = sudo_ev_base_alloc();
    CHECK(ec.evbase != NULL);
    ec.backchannel_event = sudo_ev_alloc(fd, SUDO_EV_READ | SUDO_EV_PERSIST,
        backchannel_cb, &ec);
    CHECK(ec.backchannel_event != NULL);
    CHECK(sudo_ev_add(ec.evbase, ec.backchannel_event, NULL, false) == 0);
    CHECK(sudo_ev_dispatch(ec.evbase) == 0);
    CHECK(ec.cmnd_pid == child);
    CHECK(sudo_ev_got_exit(ec.evbase) == !expect_break);
    CHECK(sudo_ev_got_break(ec.evbase) == expect_break);
    sudo_ev_free(ec.backchannel_event);
    sudo_ev_base_free(ec.evbase);
    return received;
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

static void
run_case(enum scenario scenario, char *large, int (*caller)(int))
{
    struct command_details details = { .command = probe_path };
    struct command_status status = { CMD_INVALID, 0 }, received;
    struct monitor_closure mc;
    int channel[2], errors[2], evidence[2];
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

    if (scenario == RETRY)
        CHECK(pipe(evidence) == 0);
    child = fork();
    CHECK(child != -1);
    if (child == 0) {
        char *args[] = { "event-monitor", scenario == DIRECT_EXIT ? "--child" : large, NULL };
        char *env[] = { NULL };
        int error;

        close(channel[0]);
        close(channel[1]);
        close(errors[0]);
        if (scenario == CALLER_RETRY) {
            /* Only the replacement image may report success. */
            caller(errors[1]);
            _exit(6);
        }
        if (scenario == RETRY) {
            close(evidence[0]);
            if (dup2(evidence[1], STDOUT_FILENO) == -1)
                _exit(4);
            close(evidence[1]);
        }
        execve(probe_path, args, env);
        error = errno;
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
    struct command_status announced = { CMD_PID, child };
    CHECK(send_status(channel[0], &announced) == sizeof(announced));
    CHECK(announced.type == CMD_INVALID);
    if (scenario == RETRY)
        CHECK(close(evidence[1]) == 0);
    CHECK(close(errors[1]) == 0);
    CHECK(sudo_ev_dispatch(mc.evbase) == 0);
    CHECK(mc.cmnd_pid == -1 && waitpid(child, NULL, WNOHANG) == -1 && errno == ECHILD);
    CHECK(!sudo_ev_pending(mc.errsock_event, SUDO_EV_READ, NULL));
    CHECK(send_status(channel[0], &status) == sizeof(status));
    CHECK(status.type == CMD_INVALID);
    received = receive_status(channel[1], &details, child, scenario == REPORT_ERROR);
    if (scenario == REPORT_ERROR) {
        CHECK(received.type == CMD_ERRNO && received.val == E2BIG);
    } else {
        CHECK(received.type == CMD_WSTATUS && WIFEXITED(received.val));
        if (scenario == CALLER_RETRY)
            CHECK(WEXITSTATUS(received.val) == 0);
        else
            CHECK(WEXITSTATUS(received.val) == 37);
    }
    if (scenario == RETRY) {
        struct observation before, after;
        char extra;

        CHECK(read(evidence[0], &before, sizeof(before)) == sizeof(before));
        CHECK(read(evidence[0], &after, sizeof(after)) == sizeof(after));
        CHECK(read(evidence[0], &extra, 1) == 0);
        CHECK(before.pid == child && before.error == E2BIG);
        CHECK(after.pid == child && after.error == 0);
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
run_sudo_monitor(int (*caller)(int))
{
    run_case(CALLER_RETRY, NULL, caller);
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
    struct command_status received = receive_status(channel[1], &details, getpid(), false);
    CHECK(received.type == CMD_ERRNO && received.val == ECONNRESET);
    CHECK(close(channel[1]) == 0);
}

int
main(int argc, char **argv)
{
    long limit;
    char *large;

    if (argc == 2 && strcmp(argv[1], "--retried") == 0) {
        observe(0);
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
