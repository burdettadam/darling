/*
 * Linux host monitor regression. Build with the configured sudo source and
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
 * Run unprivileged. Both children target this probe via /proc/self/exe.
 * The second has a fresh monitor closure and is not a managed guest retry.
 */
#include <config.h>
#include "exec_monitor.c"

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

static void
run_case(char *argument, int expected_error)
{
    struct command_details details = { 0 };
    struct command_status status = { CMD_INVALID, 0 }, received;
    struct monitor_closure mc;
    int channel[2], errors[2];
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

    child = fork();
    CHECK(child != -1);
    if (child == 0) {
        char *args[] = { "event-monitor", argument, NULL };
        char *env[] = { NULL };
        int error;

        close(channel[0]);
        close(channel[1]);
        close(errors[0]);
        execve("/proc/self/exe", args, env);
        error = errno;
        if (send(errors[1], &error, sizeof(error), 0) != sizeof(error))
            _exit(2);
        _exit(1);
    }
    mc.cmnd_pid = child;
    CHECK(close(errors[1]) == 0);
    CHECK(sudo_ev_dispatch(mc.evbase) == 0);
    CHECK(mc.cmnd_pid == -1 && waitpid(child, NULL, WNOHANG) == -1 && errno == ECHILD);
    CHECK(!sudo_ev_pending(mc.errsock_event, SUDO_EV_READ, NULL));
    CHECK(send_status(channel[0], &status) == sizeof(status));
    CHECK(status.type == CMD_INVALID);
    CHECK(recv(channel[1], &received, sizeof(received), MSG_WAITALL) == sizeof(received));
    if (expected_error) {
        CHECK(received.type == CMD_ERRNO && received.val == expected_error);
    } else {
        CHECK(received.type == CMD_WSTATUS && WIFEXITED(received.val));
        CHECK(WEXITSTATUS(received.val) == 37);
    }
    sudo_ev_free(mc.sigchld_event);
    sudo_ev_free(mc.errsock_event);
    sudo_ev_base_free(mc.evbase);
    CHECK(close(channel[0]) == 0);
    CHECK(close(channel[1]) == 0);
}

int
main(int argc, char **argv)
{
    long limit;
    char *large;

    if (argc != 1)
        return argc == 2 && strcmp(argv[1], "--child") == 0 ? 37 : 2;

    limit = sysconf(_SC_ARG_MAX);
    CHECK(limit > 0);
    large = malloc((size_t)limit + 1);
    CHECK(large != NULL);
    memset(large, 'x', (size_t)limit);
    large[limit] = '\0';
    run_case(large, E2BIG);
    free(large);
    run_case("--child", 0);
    puts("PASS monitor preserved E2BIG and reported exit 37 for a separate child");
    return 0;
}
