/* SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * Exercise sudo's private PTY callbacks and buffer list without changing
 * sudo or linking a command or policy path. The Darwin build exercises the
 * private terminal. Linux also tests fixed-capacity pipe backpressure.
 * Use the same unprivileged native build and environment as event-monitor.c.
 *
 *   cc -O1 -ffunction-sections -fdata-sections -Wl,--gc-sections \
 *     -I"$SUDO_SRC/include" -I"$SUDO_HOST_BUILD" -I"$SUDO_HOST_BUILD/src" \
 *     -I"$SUDO_SRC/src" -I"$SUDO_SRC/lib/util" event-relay.c \
 *     "$SUDO_HOST_BUILD/lib/util/.libs/libsudo_util.a" -lutil -ldl -lcrypto \
 *     -o event-relay
 *   timeout -s KILL 7 ./event-relay
 *
 * Use sh test-event-relay.sh to route reads and writes through Darling.
 *
 * The observers check synthetic I/O and window changes without loading
 * an I/O plugin. Window changes and job control use a private session.
 * A second process group exercises suspend_sudo_pty directly, with
 * this fixture supplying the stop reason in place of a command monitor.
 */
#include <config.h>
#ifdef __APPLE__
#include <util.h>
#else
#include <pty.h>
#endif
#include <sys/ioctl.h>
#include <sys/wait.h>
#include "exec_pty.c"
#include "exec_iolog.c"
#include "signal.c"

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
utmp_logout(const char *line, int status)
{
    (void)line;
    (void)status;
    abort();
}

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

#ifdef __APPLE__
/* Darwin has no sigtimedwait. Observe the sender while unblocking the
 * pending notification, then reblock it before the next size change. */
static volatile sig_atomic_t resize_sender, resize_count;

static void
on_resize(int signo, siginfo_t *info, void *context)
{
    (void)context;
    if (signo == SIGWINCH) {
        resize_sender = info->si_pid;
        resize_count++;
    }
}
#endif

static void
check_resize(int slave, struct exec_closure *ec)
{
    struct io_plugin io = { .version = SUDO_API_VERSION, .change_winsize = observe_size };
    struct plugin_container observer = { .u.io = &io, .debug_instance = SUDO_DEBUG_INSTANCE_INITIALIZER };
    sigset_t signals, saved, mask;
#ifdef __APPLE__
    struct sigaction action = { .sa_sigaction = on_resize, .sa_flags = SA_SIGINFO }, previous;
    sigset_t pending;
#else
    const struct timespec now = { 0, 0 };
    siginfo_t info;
#endif
    struct winsize actual;

    /* No controlling tty until after the explicit SIGWINCH checks. */
    ec->cmnd_pid = getpgrp();
    CHECK(ec->cmnd_pid > 1 && ec->cmnd_pid == getpid() && getsid(0) == getpid());
#ifdef __APPLE__
    CHECK(sigemptyset(&action.sa_mask) == 0 && sigaction(SIGWINCH, &action, &previous) == 0);
#else
    CHECK(signal(SIGWINCH, SIG_DFL) != SIG_ERR);
#endif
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
#ifdef __APPLE__
        CHECK(sigpending(&pending) == 0 && sigismember(&pending, SIGWINCH) == 1);
        CHECK(sigprocmask(SIG_UNBLOCK, &signals, NULL) == 0);
        CHECK(sigprocmask(SIG_BLOCK, &signals, NULL) == 0);
        CHECK(resize_count == (sig_atomic_t)i && resize_sender == getpid());
#else
        CHECK(sigtimedwait(&signals, &info, &now) == SIGWINCH && info.si_pid == getpid());
#endif
        CHECK(sigprocmask(SIG_BLOCK, NULL, &mask) == 0);
        CHECK(sigismember(&mask, SIGTTOU) == sigismember(&saved, SIGTTOU));
        /* A redundant sync must not notify the observer or signal again. */
        sync_ttysize(ec);
        CHECK(changes == i);
#ifdef __APPLE__
        CHECK(sigpending(&pending) == 0 && sigismember(&pending, SIGWINCH) == 0);
#else
        CHECK(sigtimedwait(&signals, NULL, &now) == -1 && errno == EAGAIN);
#endif
        requested.ws_col++;
    }
    TAILQ_REMOVE(&io_plugins, &observer, entries);
#ifdef __APPLE__
    CHECK(sigaction(SIGWINCH, &previous, NULL) == 0);
#endif
    CHECK(sigprocmask(SIG_SETMASK, &saved, NULL) == 0);
    ec->cmnd_pid = -1;
}

enum { PAGE_BYTES = 4096 };
static unsigned char payload[sizeof(((struct io_buffer *)0)->buf) + 2 * PAGE_BYTES];

static size_t seen;
static const unsigned char input[] = { 0x7f, 0xff };
static size_t consumed;

static bool
observe_input(const char *buf, unsigned int n, struct io_buffer *iob)
{
    (void)iob;
    CHECK(consumed < sizeof(input) && n == 1 && (unsigned char)*buf == input[consumed]);
    consumed++;
    return true;
}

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

#ifndef __APPLE__
static unsigned char marker[PAGE_BYTES];

static void
feed(int writer, struct io_buffer *iob, size_t end)
{
    while (seen < end) {
        const size_t next = seen + 2048;
        CHECK(next <= end && write(writer, payload + seen, 2048) == 2048);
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
#ifdef DARLING_TEST_RELAY_IO
    extern int relay_again_fd, relay_eof_fd;
    relay_again_fd = -1;
#endif

    read_callback(master, SUDO_EV_READ, iob);
#ifdef DARLING_TEST_RELAY_IO
    CHECK(relay_again_fd == master);
#endif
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
#ifdef DARLING_TEST_RELAY_IO
    relay_eof_fd = -1;
#endif
    step(iob);
#ifdef DARLING_TEST_RELAY_IO
    /* A fatal read error also retires the event. Require actual EOF. */
    CHECK(relay_eof_fd == master);
#endif
    CHECK(!iob->revent && iob->wevent && iob->len == 2 * PAGE_BYTES);
    CHECK(fcntl(master, F_GETFD) == -1 && errno == EBADF);
    drain_output(out[0], iob, sizeof(iob->buf));
    CHECK(!iob->wevent && read(out[0], &extra, 1) == 0);
#ifdef DARLING_TEST_RELAY_IO
    puts("PASS Darling returned EAGAIN then PTY EOF and sudo drained pending output");
#endif
}
#endif

/* Wait for the line discipline before asking sudo to service both directions. */
static void
readable(int fd)
{
    const struct timespec timeout = { 1, 0 };
    fd_set fds;
    CHECK(fd >= 0 && fd < FD_SETSIZE);
    FD_ZERO(&fds);
    FD_SET(fd, &fds);
    CHECK(pselect(fd + 1, &fds, NULL, NULL, &timeout, NULL) == 1 && FD_ISSET(fd, &fds));
}

static void
check_duplex(int slave, int out[2], struct io_buffer *output)
{
    struct io_buffer *in = SLIST_NEXT(output, entries);
    struct exec_closure *ec = output->ec;
    unsigned char byte;

    /* Like exec_pty, register the input reader only in raw mode. */
    CHECK(in && !sudo_ev_pending(in->revent, SUDO_EV_READ, NULL));
    struct termios term;
    CHECK(tcgetattr(out[1], &term) == 0 && (term.c_lflag & ICANON));
    ec->term_raw = sudo_term_raw(out[1], 0);
    CHECK(ec->term_raw && tcgetattr(out[1], &term) == 0 && !(term.c_lflag & ICANON));
    ec->cmnd_pid = getpid();
    add_io_events(ec);
    CHECK(sudo_ev_pending(in->revent, SUDO_EV_READ, NULL));
    CHECK(write(out[0], &input[0], 1) == 1);
    step(in);
    CHECK(consumed == 1 && in->len == 1 && sudo_ev_pending(in->wevent, SUDO_EV_WRITE, NULL));

    /* A paused user terminal must still let the command receive input.
       The PTY leader is both readable and writable in a single wait. */
    CHECK(tcflow(out[1], TCOOFF) == 0);
    CHECK(write(slave, payload, 1) == 1);
    readable(io_fds[SFD_LEADER]);
    step(output);
    CHECK(!in->len && seen == 1 && output->len == 1);
    CHECK(read(slave, &byte, 1) == 1 && byte == input[0]);

    /* A stale writable notification must keep the byte queued until resume. */
    CHECK(sudo_ev_pending(output->wevent, SUDO_EV_WRITE, NULL));
    write_callback(out[1], SUDO_EV_WRITE, output);
    CHECK(!output->off && output->len == 1 && sudo_ev_pending(output->wevent, SUDO_EV_WRITE, NULL));
    CHECK(tcflow(out[1], TCOON) == 0);

    /* Repeat on the user's terminal with the two roles reversed. */
    CHECK(write(out[0], &input[1], 1) == 1);
    readable(out[1]);
    step(in);
    CHECK(consumed == sizeof(input) && in->len == 1 && !output->len);
    CHECK(read(out[0], &byte, 1) == 1 && byte == payload[0]);
    step(in);
    CHECK(!in->len && read(slave, &byte, 1) == 1 && byte == input[1]);
    ec->cmnd_pid = -1;
    seen = 0;
}

/* Act as the shell in our private session. The relay must restore the
 * user terminal before each stop and check who owns it on each resume. */
static void
check_suspend(int slave, int out[2], struct io_buffer *output)
{
    struct exec_closure *ec = output->ec;
    struct io_buffer *in = SLIST_NEXT(output, entries);
    struct termios user, command, term;
    sigset_t set, saved;
    int tty = out[1], status;

    CHECK(getsid(0) == getpid() && tcgetpgrp(tty) == getpid());
    CHECK(tcgetattr(tty, &user) == 0 && tcgetattr(slave, &command) == 0);
    /* The supervisor and relay both need to transfer the terminal while
     * in the background. Only the relay suspends its own process group. */
    CHECK(sigemptyset(&set) == 0 && sigaddset(&set, SIGTTOU) == 0);
    CHECK(sigprocmask(SIG_BLOCK, &set, &saved) == 0);
    pid_t relay = fork();
    CHECK(relay != -1);
    if (relay == 0) {
        alarm(2);
        CHECK(setpgid(0, 0) == 0 && getpgrp() == getpid());
        ec->sudo_pid = ec->ppgrp = ec->cmnd_pid = getpid();
        CHECK(tcsetpgrp(tty, ec->ppgrp) == 0);
        CHECK(sigdelset(&saved, SIGTSTP) == 0 && sigdelset(&saved, SIGCONT) == 0);
        CHECK(sigprocmask(SIG_SETMASK, &saved, NULL) == 0);
        CHECK(check_foreground(ec) == getpid() && ec->foreground);
        ec->term_raw = sudo_term_raw(tty, 0);
        CHECK(ec->term_raw && tcgetattr(tty, &term) == 0 && !(term.c_lflag & ICANON));
        add_io_events(ec);
        CHECK(sudo_ev_pending(in->revent, SUDO_EV_READ, NULL));
        for (int pass = 0; pass < 2; pass++) {
            bool foreground = pass == 1;
            /* Leave a byte for sudo's nonblocking flush before stopping. */
            CHECK(write(slave, &payload[pass], 1) == 1);
            step(output);
            CHECK(output->len == 1 && !output->off);
            int resume = suspend_sudo_pty(ec, SIGTSTP);
            CHECK(resume == (foreground ? SIGCONT_FG : SIGCONT_BG));
            CHECK(!output->len && !output->off);
            CHECK(ec->foreground == foreground && ec->term_raw == foreground);
            CHECK(tcgetattr(tty, &term) == 0 && ((term.c_lflag & ICANON) == 0) == foreground);
            CHECK(tcgetattr(slave, &term) == 0 && term.c_cc[VERASE] == 8 + pass);
            add_io_events(ec);
            CHECK(!!sudo_ev_pending(in->revent, SUDO_EV_READ, NULL) == foreground);
            CHECK(sudo_ev_pending(output->revent, SUDO_EV_READ, NULL));
        }
        CHECK(sudo_term_restore(tty, false));
        _exit(0);
    }
    for (int pass = 0; pass < 2; pass++) {
        unsigned char byte;
        CHECK(waitpid(relay, &status, WUNTRACED) == relay);
        CHECK(WIFSTOPPED(status) && WSTOPSIG(status) == SIGTSTP);
        readable(out[0]);
        CHECK(read(out[0], &byte, 1) == 1 && byte == payload[pass]);
        CHECK(tcgetpgrp(tty) == (pass ? getpid() : relay));
        CHECK(tcgetattr(tty, &term) == 0 && term.c_lflag == user.c_lflag);
        if (!pass)
            CHECK(tcsetpgrp(tty, getpid()) == 0);
        term.c_cc[VERASE] = 8 + pass;
        CHECK(tcsetattr(tty, TCSANOW, &term) == 0);
        if (pass)
            CHECK(tcsetpgrp(tty, relay) == 0);
        CHECK(kill(relay, SIGCONT) == 0);
    }
    CHECK(waitpid(relay, &status, 0) == relay && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    CHECK(tcsetpgrp(tty, getpid()) == 0);
    CHECK(sigprocmask(SIG_SETMASK, &saved, NULL) == 0);
    CHECK(tcgetattr(tty, &term) == 0 && term.c_lflag == user.c_lflag && term.c_cc[VERASE] == 9);
    CHECK(tcsetattr(tty, TCSANOW, &user) == 0 && tcsetattr(slave, TCSANOW, &command) == 0);
}

/* With the actual user terminal role, the writer must remain open. */
static void
check_user_tty(int slave, int out[2], struct io_buffer *iob)
{
    unsigned char data[512];
    size_t got = 0;
    struct exec_closure *ec = iob->ec;

    CHECK(ioctl(out[1], TIOCSCTTY, 0) == 0);
    ec->ppgrp = getpgrp();
    CHECK(tcgetpgrp(out[1]) == ec->ppgrp);
    check_suspend(slave, out, iob);
    check_duplex(slave, out, iob);
    CHECK(write(slave, payload, sizeof(data)) == sizeof(data));
    /* Stop after the read callback. Only sudo's final flush should
       deliver this pending buffer to the user terminal. */
    step(iob);
    CHECK(iob->len > 0 && iob->len == seen && iob->off == 0 && iob->wevent);
    /* The next foreground program owns this line, even with output queued. */
    CHECK(write(out[0], "x\n", 2) == 2);
    readable(out[1]);
    CHECK(close(slave) == 0);
    pty_finish(ec, ec->cstat);
    CHECK(SLIST_EMPTY(&iobufs) && !ec->term_raw && seen == sizeof(data));
    CHECK(ec->cstat->type == CMD_INVALID);
    while (got < sizeof(data)) {
        ssize_t n = read(out[0], data + got, sizeof(data) - got);
        CHECK(n > 0);
        got += (size_t)n;
    }
    CHECK(memcmp(data, payload, sizeof(data)) == 0);
    readable(out[1]);
    CHECK(read(out[1], data, 2) == 2 && memcmp(data, "x\n", 2) == 0);
}

static void
run_relay(bool user_tty)
{
    struct command_status status = { CMD_INVALID, 0 };
    struct command_details details = { 0 };
    struct exec_closure ec = { .cmnd_pid = -1, .cstat = &status, .details = &details };
    struct io_buffer *iob;
    int master, slave, out[2];
    int saved_flags = 0, alias = -1;
    struct termios term, saved;

#ifdef __APPLE__
    CHECK(user_tty); /* Fixed pipe capacity is a Linux-only test. */
#endif
    seen = 0;
    CHECK(openpty(&master, &slave, NULL, NULL, NULL) == 0);
    CHECK(tcgetattr(slave, &term) == 0);
    if (user_tty)
        cfmakeraw(&term);
    term.c_oflag &= ~OPOST;
    CHECK(tcsetattr(slave, TCSANOW, &term) == 0);
    if (user_tty) {
        CHECK(openpty(&out[0], &out[1], NULL, NULL, NULL) == 0);
        saved_flags = fcntl(out[1], F_GETFL);
        CHECK(saved_flags != -1 && !(saved_flags & O_NONBLOCK));
        alias = dup(out[1]);
        CHECK(alias != -1 && fcntl(alias, F_SETFD, FD_CLOEXEC) == 0);
        CHECK(tcgetattr(out[1], &saved) == 0 && (saved.c_lflag & ICANON));
    }
#ifndef __APPLE__
    else {
        CHECK(pipe(out) == 0 && fcntl(out[1], F_SETPIPE_SZ, PAGE_BYTES) == PAGE_BYTES);
    }
#endif
    io_fds[SFD_LEADER] = master;
    io_fds[SFD_USERTTY] = user_tty ? out[1] : -1;
    ec.evbase = sudo_ev_base_alloc();
    CHECK(ec.evbase != NULL);
    if (user_tty)
        io_buf_new(out[1], master, observe_input, read_callback, write_callback, &ec);
    io_buf_new(master, out[1], observe_output, read_callback, write_callback, &ec);
    add_io_events(&ec);
    iob = SLIST_FIRST(&iobufs);
    CHECK(iob != NULL);
    if (user_tty) {
        CHECK(fcntl(alias, F_GETFL) == (saved_flags | O_NONBLOCK));
        check_resize(slave, &ec);
        check_user_tty(slave, out, iob);
        CHECK(fcntl(out[1], F_GETFL) == saved_flags && fcntl(alias, F_GETFL) == saved_flags);
        CHECK(fcntl(alias, F_GETFD) == FD_CLOEXEC && close(alias) == 0);
        CHECK(tcgetattr(out[1], &term) == 0);
        CHECK(term.c_iflag == saved.c_iflag && term.c_oflag == saved.c_oflag);
        CHECK(term.c_lflag == saved.c_lflag && term.c_cflag == saved.c_cflag);
        CHECK(memcmp(term.c_cc, saved.c_cc, sizeof(term.c_cc)) == 0);
        CHECK(close(out[1]) == 0);
    }
#ifndef __APPLE__
    else {
        check_backpressure(slave, master, out, iob);
        free_io_bufs();
    }
#endif
    CHECK(close(out[0]) == 0);
    sudo_ev_base_free(ec.evbase);
}

static void
wait_for_relay(pid_t child)
{
    int status;
    pid_t result;
    do {
        result = waitpid(child, &status, 0);
    } while (result == -1 && errno == EINTR);
    CHECK(result == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
}

#ifndef __APPLE__
/* A pipeline reader exits while sudo still has a page queued for stdout. */
static void
check_broken_output(void (*initial)(int))
{
    pid_t child = fork();
    CHECK(child != -1);
    if (child != 0) {
        wait_for_relay(child);
        return;
    }
    struct command_status status = { CMD_INVALID, 0 };
    struct command_details details = { 0 };
    struct exec_closure ec = { .cmnd_pid = -1, .cstat = &status, .details = &details };
    struct sigaction sa;
    sigset_t signals;
    unsigned char page[PAGE_BYTES];
    int source[2], sink[2];

    CHECK(signal(SIGPIPE, initial) != SIG_ERR);
    CHECK(sigemptyset(&signals) == 0 && sigaddset(&signals, SIGPIPE) == 0);
    CHECK(sigprocmask(SIG_UNBLOCK, &signals, NULL) == 0);
    save_signals();
    init_signals();
    CHECK(sigaction(SIGPIPE, NULL, &sa) == 0 && sa.sa_handler == SIG_IGN);
    CHECK(pipe(source) == 0 && pipe(sink) == 0);
    CHECK(fcntl(sink[1], F_SETPIPE_SZ, PAGE_BYTES) == PAGE_BYTES);
    CHECK(dup2(sink[1], STDOUT_FILENO) == STDOUT_FILENO && close(sink[1]) == 0);
    io_fds[SFD_LEADER] = io_fds[SFD_USERTTY] = -1;
    ec.evbase = sudo_ev_base_alloc();
    CHECK(ec.evbase != NULL);
    io_buf_new(source[0], STDOUT_FILENO, observe_output, read_callback, write_callback, &ec);
    add_io_events(&ec);
    struct io_buffer *iob = SLIST_FIRST(&iobufs);
    CHECK(iob != NULL);
    seen = 0;
    CHECK(write(STDOUT_FILENO, marker, PAGE_BYTES) == PAGE_BYTES);
    feed(source[1], iob, 2 * PAGE_BYTES);
#ifdef DARLING_TEST_RELAY_IO
    extern long relay_stdout_result;
    CHECK(relay_stdout_result == -35); /* Darwin EAGAIN */
#endif
    CHECK(read(sink[0], page, PAGE_BYTES) == PAGE_BYTES && memcmp(page, marker, PAGE_BYTES) == 0);
    step(iob);
#ifdef DARLING_TEST_RELAY_IO
    CHECK(relay_stdout_result == PAGE_BYTES);
#endif
    CHECK(iob->off == PAGE_BYTES && iob->len == 2 * PAGE_BYTES);
    CHECK(read(sink[0], page, PAGE_BYTES) == PAGE_BYTES && memcmp(page, payload, PAGE_BYTES) == 0);
    CHECK(close(sink[0]) == 0);
    step(iob);
#ifdef DARLING_TEST_RELAY_IO
    CHECK(relay_stdout_result == -EPIPE);
#endif
    CHECK(!iob->revent && !iob->wevent);
    CHECK(fcntl(source[0], F_GETFD) == -1 && errno == EBADF);
    CHECK(fcntl(STDOUT_FILENO, F_GETFD) != -1);
    CHECK(close(source[1]) == 0);
    free_io_bufs();
    sudo_ev_base_free(ec.evbase);
    restore_signals();
    CHECK(sigaction(SIGPIPE, NULL, &sa) == 0 && sa.sa_handler == initial);
    _exit(0);
}
#endif

int
main(void)
{
    alarm(5);
    for (size_t i = 0; i < sizeof(payload); i++)
        payload[i] = (unsigned char)(i * 31 + i / PAGE_BYTES);
#ifndef __APPLE__
    memset(marker, 0xa5, sizeof(marker));
    run_relay(false);
    check_broken_output(SIG_DFL);
    check_broken_output(SIG_IGN);
    puts("PASS sudo retired both relay events after partial stdout and restored SIGPIPE");
#endif
    /* Give the relay its own session for SIGWINCH and foreground cleanup.
       Closing the private controlling terminal can generate SIGHUP. */
    pid_t child = fork();
    CHECK(child != -1);
    if (child == 0) {
        alarm(3);
        CHECK(setsid() == getpid());
        CHECK(signal(SIGHUP, SIG_IGN) != SIG_ERR);
        run_relay(true);
        _exit(0);
    }
    wait_for_relay(child);
    puts("PASS sudo PTY relay restored the terminal across background and foreground resumes");
    puts("PASS sudo PTY relay resized, exchanged input and output, and preserved the next line on cleanup");
    return 0;
}
