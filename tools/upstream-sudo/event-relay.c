/* SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * Exercise sudo's private output callbacks and buffer list without changing
 * sudo or linking a command or policy path. Linux x86_64 host only.
 * Use the same unprivileged native build and environment as event-monitor.c.
 *
 *   cc -O1 -ffunction-sections -fdata-sections -Wl,--gc-sections \
 *     -I"$SUDO_SRC/include" -I"$SUDO_HOST_BUILD" -I"$SUDO_HOST_BUILD/src" \
 *     -I"$SUDO_SRC/src" -I"$SUDO_SRC/lib/util" event-relay.c \
 *     "$SUDO_HOST_BUILD/lib/util/.libs/libsudo_util.a" -lutil -ldl -lcrypto \
 *     -o event-relay
 *   timeout -s KILL 7 ./event-relay
 *
 * The observers check synthetic output and window changes without loading
 * an I/O plugin. The test uses its own process group for SIGWINCH.
 */
#include <config.h>
#include <pty.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include "exec_pty.c"
#include "exec_iolog.c"

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL line %d, %s\n", __LINE__, #expr); \
    exit(1); \
} } while (0)

void
terminate_command(pid_t pid, bool group)
{
    (void)pid;
    (void)group;
    abort();
}

int sudo_debug_instance = SUDO_DEBUG_INSTANCE_INITIALIZER;
struct plugin_container_list io_plugins = TAILQ_HEAD_INITIALIZER(io_plugins);

bool
audit_error(const char *name, unsigned int type, const char *message, char * const info[])
{
    (void)name;
    (void)type;
    (void)message;
    (void)info;
    abort();
}

static unsigned int changes;
static struct winsize requested;

static int
observe_size(unsigned int rows, unsigned int cols, const char **errstr)
{
    sigset_t mask;
    (void)errstr;

    CHECK(rows == requested.ws_row && cols == requested.ws_col);
    CHECK(sigprocmask(SIG_BLOCK, NULL, &mask) == 0);
    CHECK(sigismember(&mask, SIGTTOU) == 1);
    changes++;
    return 1;
}

static void
check_resize(int slave, struct exec_closure *ec)
{
    struct io_plugin io = { .version = SUDO_API_VERSION, .change_winsize = observe_size };
    struct plugin_container observer = { .u.io = &io, .debug_instance = SUDO_DEBUG_INSTANCE_INITIALIZER };
    const struct timespec now = { 0, 0 };
    sigset_t signals, saved, mask;
    siginfo_t info;
    struct winsize actual;

    /* Never send SIGWINCH to a caller's process group. A new session
       also keeps kernel notifications from a controlling tty separate. */
    pid_t child = fork();
    CHECK(child != -1);
    if (child != 0) {
        int status;
        pid_t result;
        do {
            result = waitpid(child, &status, 0);
        } while (result == -1 && errno == EINTR);
        CHECK(result == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
        return;
    }
    alarm(3);
    ec->cmnd_pid = setsid();
    CHECK(ec->cmnd_pid > 1 && ec->cmnd_pid == getpid());
    CHECK(signal(SIGWINCH, SIG_DFL) != SIG_ERR);
    CHECK(sigemptyset(&signals) == 0 && sigaddset(&signals, SIGWINCH) == 0);
    CHECK(sigprocmask(SIG_BLOCK, &signals, &saved) == 0);
    init_ttyblock();
    TAILQ_INSERT_TAIL(&io_plugins, &observer, entries);
    requested = (struct winsize){ .ws_row = 31, .ws_col = 97, .ws_xpixel = 776, .ws_ypixel = 496 };
    for (unsigned int i = 1; i <= 2; i++) {
        CHECK(ioctl(io_fds[SFD_USERTTY], TIOCSWINSZ, &requested) == 0);
        sync_ttysize(ec);
        CHECK(changes == i && ec->rows == requested.ws_row && ec->cols == requested.ws_col);
        CHECK(ioctl(slave, TIOCGWINSZ, &actual) == 0);
        CHECK(memcmp(&actual, &requested, sizeof(actual)) == 0);
        CHECK(sigtimedwait(&signals, &info, &now) == SIGWINCH && info.si_pid == getpid());
        CHECK(sigprocmask(SIG_BLOCK, NULL, &mask) == 0);
        CHECK(sigismember(&mask, SIGTTOU) == sigismember(&saved, SIGTTOU));
        /* A redundant sync must not notify the observer or signal again. */
        sync_ttysize(ec);
        CHECK(changes == i);
        CHECK(sigtimedwait(&signals, NULL, &now) == -1 && errno == EAGAIN);
        requested.ws_col++;
    }
    TAILQ_REMOVE(&io_plugins, &observer, entries);
    CHECK(sigprocmask(SIG_SETMASK, &saved, NULL) == 0);
    _exit(0);
}

enum { PAGE_BYTES = 4096 };
static unsigned char payload[sizeof(((struct io_buffer *)0)->buf) + 2 * PAGE_BYTES];
static unsigned char marker[PAGE_BYTES];
static size_t seen;

static bool
observe_output(const char *buf, unsigned int n, struct io_buffer *iob)
{
    (void)iob;
    CHECK(n <= sizeof(payload) - seen);
    CHECK(memcmp(buf, payload + seen, n) == 0);
    seen += n;
    return true;
}

static void
step(struct io_buffer *iob)
{
    CHECK(sudo_ev_loop(iob->ec->evbase, SUDO_EVLOOP_ONCE) == 0);
    CHECK(iob->ec->cstat->type == CMD_INVALID);
}

static void
feed(int slave, struct io_buffer *iob, size_t end)
{
    while (seen < end) {
        const size_t next = seen + 2048;
        CHECK(next <= end && write(slave, payload + seen, 2048) == 2048);
        while (seen < next)
            step(iob);
        CHECK(seen == next);
    }
    CHECK(iob->off == 0 && iob->wevent && sudo_ev_pending(iob->wevent, SUDO_EV_WRITE, NULL));
    /* Model a writable notification followed by a full destination. */
    write_callback(sudo_ev_get_fd(iob->wevent), SUDO_EV_WRITE, iob);
    CHECK(iob->off == 0 && iob->wevent && sudo_ev_pending(iob->wevent, SUDO_EV_WRITE, NULL));
}

static void
drain_output(int fd, struct io_buffer *iob, size_t start)
{
    unsigned char chunk[PAGE_BYTES];
    CHECK(read(fd, chunk, sizeof(chunk)) == sizeof(chunk));
    CHECK(memcmp(chunk, marker, sizeof(chunk)) == 0);
    for (size_t pos = start; pos < seen; pos += sizeof(chunk)) {
        step(iob);
        CHECK(read(fd, chunk, sizeof(chunk)) == sizeof(chunk));
        CHECK(memcmp(chunk, payload + pos, sizeof(chunk)) == 0);
        if (pos + sizeof(chunk) < seen)
            CHECK(iob->off == pos + sizeof(chunk) - start && iob->len == seen - start);
    }
    CHECK(!iob->off && !iob->len);
}

/* A pipe makes short writes and EAGAIN repeatable. */
static void
check_backpressure(int slave, int master, int out[2], struct io_buffer *iob)
{
    unsigned char extra;

    read_callback(master, SUDO_EV_READ, iob);
    CHECK(iob->len == 0 && iob->revent && sudo_ev_pending(iob->revent, SUDO_EV_READ, NULL));
    CHECK(write(out[1], marker, PAGE_BYTES) == PAGE_BYTES);
    feed(slave, iob, sizeof(iob->buf));
    CHECK(iob->revent && !sudo_ev_pending(iob->revent, SUDO_EV_READ, NULL));
    drain_output(out[0], iob, 0);
    CHECK(iob->revent && sudo_ev_pending(iob->revent, SUDO_EV_READ, NULL));

    /* EOF must retire only the reader until all remaining bytes drain. */
    CHECK(write(out[1], marker, PAGE_BYTES) == PAGE_BYTES);
    feed(slave, iob, sizeof(payload));
    CHECK(close(slave) == 0);
    step(iob);
    CHECK(!iob->revent && iob->wevent && iob->len == 2 * PAGE_BYTES);
    CHECK(fcntl(master, F_GETFD) == -1 && errno == EBADF);
    drain_output(out[0], iob, sizeof(iob->buf));
    CHECK(!iob->wevent && read(out[0], &extra, 1) == 0);
}

/* With the actual user terminal role, the writer must remain open. */
static void
check_user_tty(int slave, int out[2], struct io_buffer *iob)
{
    unsigned char data[512];
    size_t got = 0;

    CHECK(write(slave, payload, sizeof(data)) == sizeof(data));
    CHECK(close(slave) == 0);
    while (iob->revent || iob->wevent)
        step(iob);
    CHECK(seen == sizeof(data));
    while (got < sizeof(data)) {
        ssize_t n = read(out[0], data + got, sizeof(data) - got);
        CHECK(n > 0);
        got += (size_t)n;
    }
    CHECK(memcmp(data, payload, sizeof(data)) == 0);
}

static void
run_relay(bool user_tty)
{
    struct command_status status = { CMD_INVALID, 0 };
    struct exec_closure ec = { .cmnd_pid = -1, .cstat = &status };
    struct io_buffer *iob;
    int master, slave, out[2];
    struct termios term, saved;

    seen = 0;
    CHECK(openpty(&master, &slave, NULL, NULL, NULL) == 0);
    CHECK(tcgetattr(slave, &term) == 0);
    term.c_oflag &= ~OPOST;
    CHECK(tcsetattr(slave, TCSANOW, &term) == 0);
    if (user_tty) {
        CHECK(openpty(&out[0], &out[1], NULL, NULL, NULL) == 0);
        CHECK(tcgetattr(out[1], &saved) == 0 && (saved.c_lflag & ICANON));
        CHECK(sudo_term_raw(out[1], 0));
        CHECK(tcgetattr(out[1], &term) == 0 && !(term.c_lflag & ICANON));
        ec.term_raw = true;
    } else {
        CHECK(pipe(out) == 0 && fcntl(out[1], F_SETPIPE_SZ, PAGE_BYTES) == PAGE_BYTES);
    }
    io_fds[SFD_LEADER] = master;
    io_fds[SFD_USERTTY] = user_tty ? out[1] : -1;
    ec.evbase = sudo_ev_base_alloc();
    CHECK(ec.evbase != NULL);
    io_buf_new(master, out[1], observe_output, read_callback, write_callback, &ec);
    add_io_events(&ec);
    iob = SLIST_FIRST(&iobufs);
    CHECK(iob != NULL);
    if (user_tty) {
        check_resize(slave, &ec);
        check_user_tty(slave, out, iob);
        CHECK(sudo_term_restore(out[1], false));
        CHECK(tcgetattr(out[1], &term) == 0);
        CHECK(term.c_iflag == saved.c_iflag && term.c_oflag == saved.c_oflag);
        CHECK(term.c_lflag == saved.c_lflag && term.c_cflag == saved.c_cflag);
        CHECK(memcmp(term.c_cc, saved.c_cc, sizeof(term.c_cc)) == 0);
        CHECK(close(out[1]) == 0);
    } else {
        check_backpressure(slave, master, out, iob);
    }
    CHECK(close(out[0]) == 0);
    SLIST_REMOVE_HEAD(&iobufs, entries);
    free(iob);
    sudo_ev_base_free(ec.evbase);
}

int
main(void)
{
    alarm(5);
    memset(marker, 0xa5, sizeof(marker));
    for (size_t i = 0; i < sizeof(payload); i++)
        payload[i] = (unsigned char)(i * 31 + i / PAGE_BYTES);
    run_relay(false);
    run_relay(true);
    puts("PASS sudo PTY relay resized, resumed, drained after EOF and retained the user terminal");
    return 0;
}
