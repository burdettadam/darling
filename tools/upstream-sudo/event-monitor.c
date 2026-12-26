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
#ifdef DARLING_TEST_SUDO_MONITOR
#include <pty.h>
#include <sys/ioctl.h>
#endif
#include "exec_monitor.c"
#include "exec_pty.c"

#ifdef __APPLE__
#include <limits.h>
#include <libproc.h>
#include <mach-o/dyld.h>
#include "credential-boundaries/installed-groups.h"
static char probe_path[PATH_MAX];
#else
static char probe_path[] = "/proc/self/exe";
#endif

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL line %d, %s\n", __LINE__, #expr); \
    exit(1); \
} } while (0)

/* Only the Linux caller test acquires a private controlling terminal. */
int io_fds[6];
static pid_t timeout_target;

void
terminate_command(pid_t pid, bool group)
{
    /* Only record the timeout request. Never terminate the test child. */
    CHECK(group && pid > 1 && timeout_target == pid);
    timeout_target = 0;
}

enum scenario { REPORT_ERROR, IGNORE_TTIN, IGNORE_TTOU, RETRY, CALLER_ERROR, CALLER_RETRY };

/* Parent suspension, tracing, plugins and I/O scheduling remain out of scope. */
int exec_ptrace_seize(pid_t child) { abort(); }
bool exec_ptrace_stopped(pid_t child, int status, void *intercept) { abort(); }
void log_suspend(void *v, int signo) { abort(); }
void log_winchange(struct exec_closure *ec, unsigned int rows, unsigned int cols) { abort(); }
void del_io_events(bool nonblocking) { abort(); }

int
sudo_sigaction(int signo, struct sigaction *sa, struct sigaction *osa)
{
#ifdef DARLING_TEST_SUDO_MONITOR
    if (signo == SIGCONT)
        return sigaction(signo, sa, osa);
#endif
    abort();
}

void
add_io_events(struct exec_closure *ec)
{
#ifdef DARLING_TEST_SUDO_MONITOR
    if (ec->foreground && ec->term_raw && !TAILQ_EMPTY(&monitor_messages))
        return;
#endif
    abort();
}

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
    uid_t ruid, euid;
    gid_t rgid, egid;
#ifdef __APPLE__
    int tainted;
    uid_t saved_uid;
    gid_t saved_gid;
    int installed_count;
    gid_t installed[NGROUPS_MAX];
#endif
};

static struct observation
identity(int error)
{
    struct observation result = {
        .pid = getpid(), .error = error, .ruid = getuid(), .euid = geteuid(),
        .rgid = getgid(), .egid = getegid(),
    };
#ifdef __APPLE__
    struct proc_bsdshortinfo info = { 0 };
    CHECK(proc_pidinfo(result.pid, PROC_PIDT_SHORTBSDINFO, 0, &info, sizeof(info)) == sizeof(info));
    CHECK(info.pbsi_pid == (uint32_t)result.pid &&
        info.pbsi_ruid == result.ruid && info.pbsi_uid == result.euid &&
        info.pbsi_rgid == result.rgid && info.pbsi_gid == result.egid);
    result.saved_uid = info.pbsi_svuid;
    result.saved_gid = info.pbsi_svgid;
    CHECK(result.saved_uid == result.euid && result.saved_gid == result.egid);
    result.tainted = issetugid();
    /* sudo's Darwin feature flags select directory membership for getgroups.
     * The separately compiled POSIX reader observes the process access list. */
    result.installed_count = darling_installed_groups(NGROUPS_MAX, result.installed);
    CHECK(result.installed_count >= 0 && result.installed_count <= NGROUPS_MAX);
#endif
    return result;
}

static void
observe(int error)
{
    const struct observation record = identity(error);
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
same_identity(const struct observation *record, const struct observation *baseline)
{
#ifdef __APPLE__
    /* The launcher may already have changed IDs. Ordinary exec preserves
     * the inherited taint, including across a failed attempt. */
    if (record->tainted != baseline->tainted ||
        record->saved_uid != baseline->saved_uid || record->saved_gid != baseline->saved_gid ||
        record->installed_count != baseline->installed_count ||
        memcmp(record->installed, baseline->installed,
            baseline->installed_count * sizeof(*baseline->installed)) != 0)
        return false;
#endif
    return record->ruid == baseline->ruid && record->euid == baseline->euid &&
        record->rgid == baseline->rgid && record->egid == baseline->egid;
}

static bool
replacement_ready(int fd, enum scenario scenario, pid_t child, const struct observation *baseline)
{
    if (scenario == CALLER_RETRY) {
        char ready;
        return read_evidence(fd, &ready, 1) && ready == 'D';
    }
    struct observation before, after;
    return read_evidence(fd, &before, sizeof(before)) &&
        read_evidence(fd, &after, sizeof(after)) &&
        before.pid == child && before.error == E2BIG &&
        after.pid == child && after.error == 0 &&
        same_identity(&before, baseline) && same_identity(&after, baseline);
}

#ifdef DARLING_TEST_SUDO_MONITOR
/* The private monitor is the session leader. The replacement reopens
 * its controlling tty after exec, with no inherited PTY descriptors. */
static void
read_from_background(int fd)
{
    sigset_t set;
    int signo;
    char byte;
    int tty = open("/dev/tty", O_RDONLY | O_CLOEXEC);
    CHECK(tty >= 0 && getsid(0) == getppid() && tcgetpgrp(tty) == getppid());
    CHECK(signal(SIGTTIN, SIG_DFL) != SIG_ERR);
    CHECK(signal(SIGCONT, SIG_DFL) != SIG_ERR);
    CHECK(sigemptyset(&set) == 0 && sigaddset(&set, SIGTTIN) == 0 &&
        sigprocmask(SIG_UNBLOCK, &set, NULL) == 0);
    CHECK(sigemptyset(&set) == 0 && sigaddset(&set, SIGCONT) == 0 &&
        sigprocmask(SIG_BLOCK, &set, NULL) == 0);
    CHECK(read(tty, &byte, 1) == 1 && byte == 'F');
    CHECK(sigwait(&set, &signo) == 0 && signo == SIGCONT && tcgetpgrp(tty) == getpgrp());
    CHECK(write(fd, &byte, 1) == 1);
    CHECK(sigwait(&set, &signo) == 0 && signo == SIGCONT && tcgetpgrp(tty) == getppid());
    CHECK(write(fd, "B", 1) == 1 && close(tty) == 0);
}

static bool
resume_reader(struct monitor_closure *mc, struct exec_closure *ec, int evidence)
{
    const int tty = io_fds[SFD_FOLLOWER];
    siginfo_t info;
    sigset_t set, saved;
    char byte;
    int rc;

    /* The parent side models an already foreground, raw user terminal.
     * The command-side PTY and both process groups are real. */
    ec->foreground = ec->term_raw = true;
    mc->cmnd_pgrp = mc->cmnd_pid;
    CHECK(tcgetpgrp(tty) == mc->mon_pgrp && mc->mon_pgrp == getpid());
    CHECK(write(evidence, "T", 1) == 1);
    do {
        rc = waitid(P_PID, mc->cmnd_pid, &info, WSTOPPED | WEXITED | WNOWAIT);
    } while (rc == -1 && errno == EINTR);
    CHECK(rc == 0 && info.si_pid == mc->cmnd_pid && info.si_code == CLD_STOPPED &&
        info.si_status == SIGTTIN);
    /* Leave waitpid and the stopped status message to sudo. */
    CHECK(sudo_ev_loop(mc->evbase, SUDO_EVLOOP_ONCE) == 0);
    CHECK(mc->cstat->type == CMD_INVALID && mc->cmnd_pgrp == mc->cmnd_pid);
    CHECK(sudo_ev_loop(ec->evbase, SUDO_EVLOOP_ONCE) == 0);
    struct monitor_message *msg = TAILQ_FIRST(&monitor_messages);
    CHECK(msg && msg->cstat.type == CMD_SIGNO && msg->cstat.val == SIGCONT_FG);
    CHECK(sudo_ev_loop(ec->evbase, SUDO_EVLOOP_ONCE) == 0 && TAILQ_EMPTY(&monitor_messages));
    CHECK(sudo_ev_loop(mc->evbase, SUDO_EVLOOP_ONCE) == 0);
    CHECK(tcgetpgrp(tty) == mc->cmnd_pid);
    CHECK(write(io_fds[SFD_LEADER], "F", 1) == 1);
    bool foreground = read_evidence(evidence, &byte, 1) && byte == 'F';

    /* The monitor must be able to reclaim the tty from the background. */
    CHECK(sigemptyset(&set) == 0 && sigaddset(&set, SIGTTOU) == 0 &&
        sigprocmask(SIG_BLOCK, &set, &saved) == 0);
    schedule_signal(ec, SIGCONT_BG);
    CHECK(sudo_ev_loop(ec->evbase, SUDO_EVLOOP_ONCE) == 0 && TAILQ_EMPTY(&monitor_messages));
    CHECK(sudo_ev_loop(mc->evbase, SUDO_EVLOOP_ONCE) == 0);
    CHECK(sigprocmask(SIG_SETMASK, &saved, NULL) == 0);
    CHECK(tcgetpgrp(tty) == mc->mon_pgrp);
    bool background = read_evidence(evidence, &byte, 1) && byte == 'B';
    CHECK(ec->cstat->type == CMD_INVALID && mc->cstat->type == CMD_INVALID);
    return foreground && background;
}
#endif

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
#ifdef DARLING_TEST_SUDO_MONITOR
    CHECK(read(fd, &step, 1) == 1 && step == 'T');
    read_from_background(fd);
#endif
    CHECK(read(STDIN_FILENO, &step, 1) == 1 && step == 'Q');
}

static bool
check_timeout(struct monitor_closure *mc, struct exec_closure *ec)
{
    /* libsudo_util has one signal base per process. Share the monitor's
     * signal base with the parent callback so SIGCHLD stays registered.
     * The parent and monitor still use separate socket event loops. */
    ec->sigalrm_event = sudo_ev_alloc(SIGALRM, SUDO_EV_SIGINFO, signal_cb_pty, ec);
    CHECK(ec->sigalrm_event != NULL);
    CHECK(sudo_ev_add(mc->evbase, ec->sigalrm_event, NULL, false) == 0);
    CHECK(TAILQ_EMPTY(&monitor_messages) && timeout_target == 0);
    /* The combined XNU fixture also has a process alarm. Its runner
     * enforces an independent deadline throughout the callback test. */
    unsigned int watchdog = alarm(1);
#ifdef DARLING_TEST_SUDO_MONITOR
    CHECK(watchdog > 1 && watchdog <= 10);
#else
    CHECK(watchdog == 0);
#endif
    CHECK(sudo_ev_loop(mc->evbase, SUDO_EVLOOP_ONCE) == 0);
    CHECK(alarm(0) == 0);
    sudo_ev_free(ec->sigalrm_event);
    ec->sigalrm_event = NULL;
    if (watchdog)
        CHECK(alarm(watchdog - 1) == 0);

    struct monitor_message *msg = TAILQ_FIRST(&monitor_messages);
    CHECK(msg && msg->cstat.type == CMD_SIGNO && msg->cstat.val == SIGALRM);
    CHECK(TAILQ_NEXT(msg, entries) == NULL);
    CHECK(sudo_ev_loop(ec->evbase, SUDO_EVLOOP_ONCE) == 0 && TAILQ_EMPTY(&monitor_messages));
    timeout_target = ec->cmnd_pid;
    CHECK(sudo_ev_loop(mc->evbase, SUDO_EVLOOP_ONCE | SUDO_EVLOOP_NONBLOCK) == 0);
    return timeout_target == 0 && mc->cmnd_pid == ec->cmnd_pid &&
        mc->cstat->type == CMD_INVALID && ec->cstat->type == CMD_INVALID &&
        waitpid(mc->cmnd_pid, NULL, WNOHANG) == 0;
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
    if (ok)
        ok = check_timeout(mc, ec);
#ifdef DARLING_TEST_SUDO_MONITOR
    if (ok)
        ok = resume_reader(mc, ec, evidence);
#endif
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
    gid_t *groups = NULL, *returned = NULL;
    int ngroups = 0;
    struct observation baseline = { 0 };
    pid_t child;

    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, channel) == 0);
    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, errors) == 0);
#ifdef DARLING_TEST_XNU_WAIT
    /* Put the error event in the second Darwin fd_mask word and both
     * directions of the retry channel in the third, past a Linux word. */
    int error_reader = fcntl(errors[0], F_DUPFD_CLOEXEC, 32);
    CHECK(error_reader >= 32 && error_reader < 64 && close(errors[0]) == 0);
    errors[0] = error_reader;
    if (retry) {
        for (int i = 0; i < 2; ++i) {
            int endpoint = fcntl(channel[i], F_DUPFD_CLOEXEC, 64);
            CHECK(endpoint >= 64 && endpoint < 96 && close(channel[i]) == 0);
            channel[i] = endpoint;
        }
    }
#endif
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
    if (scenario == RETRY) {
        baseline = identity(0);
        ngroups = getgroups(0, NULL);
        CHECK(ngroups >= 0);
        if (ngroups) {
            groups = calloc(ngroups, sizeof(*groups));
            returned = calloc(ngroups, sizeof(*returned));
            CHECK(groups && returned && getgroups(ngroups, groups) == ngroups);
        }
    }
    child = fork();
    CHECK(child != -1);
    if (child == 0) {
        char *args[] = { "event-monitor", large, NULL };
        char *env[] = { NULL };
        int error;

        close(channel[0]);
        close(channel[1]);
        close(errors[0]);
        if (scenario == IGNORE_TTIN || scenario == IGNORE_TTOU) {
            /* Check all three job-control stops across the same two execs. */
            bool input = scenario == IGNORE_TTIN;
            if (signal(SIGTTIN, input ? SIG_IGN : SIG_DFL) == SIG_ERR ||
                signal(SIGTTOU, input ? SIG_DFL : SIG_IGN) == SIG_ERR ||
                signal(SIGTSTP, input ? SIG_IGN : SIG_DFL) == SIG_ERR)
                _exit(8);
            args[1] = input ? "--ignore-ttin" : "--ignore-ttou";
        }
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
            if (getgroups(ngroups, returned) != ngroups ||
                    (ngroups && memcmp(groups, returned, ngroups * sizeof(*groups)) != 0))
                _exit(9);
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
    free(groups);
    free(returned);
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
            replacement_ready(evidence[0], scenario, child, &baseline);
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
#ifdef DARLING_TEST_XNU_WAIT
    extern bool monitor_wait_verified(pid_t, bool);
    CHECK(monitor_wait_verified(child, scenario == CALLER_RETRY));
#endif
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
    struct termios term;
    int *leader = &io_fds[SFD_LEADER], *follower = &io_fds[SFD_FOLLOWER];
    CHECK(setsid() == getpid());
    CHECK(openpty(leader, follower, NULL, NULL, NULL) == 0);
    CHECK(fcntl(*leader, F_SETFD, FD_CLOEXEC) == 0 && fcntl(*follower, F_SETFD, FD_CLOEXEC) == 0);
    CHECK(pty_make_controlling(ttyname(*follower)) && tcgetattr(*follower, &term) == 0);
    cfmakeraw(&term);
    CHECK(tcsetattr(*follower, TCSANOW, &term) == 0);
    run_case(CALLER_RETRY, NULL, caller);
#ifdef DARLING_TEST_XNU_WAIT
    puts("PASS XNU wait4 reported the PTY stop, both exits and final ECHILD");
    puts("PASS XNU pselect delivered sudo read and write events with intact descriptor set boundaries");
#endif
    CHECK(signal(SIGHUP, SIG_IGN) != SIG_ERR);
    CHECK(close(*follower) == 0 && close(*leader) == 0);
    puts("PASS sudo resumed a stopped PTY reader and reclaimed the foreground group");
    puts("PASS sudo monitor observed an open, empty error socket after cancellation");
    puts("PASS sudo monitor observed error socket EOF before replacement exit");
    puts("PASS sudo monitor forwarded both queued signals to the replacement group");
    puts("PASS sudo alarm requested a timeout for the live replacement group");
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
    if (argc == 2 && (strcmp(argv[1], "--ignore-ttin") == 0 ||
                     strcmp(argv[1], "--ignore-ttou") == 0)) {
        struct sigaction in, out, stop;
        bool input = strcmp(argv[1], "--ignore-ttin") == 0;
        CHECK(sigaction(SIGTTIN, NULL, &in) == 0);
        CHECK(sigaction(SIGTTOU, NULL, &out) == 0);
        CHECK(sigaction(SIGTSTP, NULL, &stop) == 0);
        CHECK(stop.sa_handler == (input ? SIG_IGN : SIG_DFL));
        CHECK(in.sa_handler == (input ? SIG_IGN : SIG_DFL));
        CHECK(out.sa_handler == (input ? SIG_DFL : SIG_IGN));
        return 37;
    }
    if (argc != 1)
        return 2;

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
    run_case(IGNORE_TTIN, NULL, NULL);
    run_case(IGNORE_TTOU, NULL, NULL);
    puts("PASS direct exec preserved opposite SIGTTIN and SIGTTOU dispositions");
    run_case(RETRY, large, NULL);
    check_lost_monitor();
    free(large);
    puts("PASS sudo parent received PID, E2BIG, direct and retry exits, and detected monitor EOF");
    return 0;
}
#endif
