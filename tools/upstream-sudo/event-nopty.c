/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exercise sudo's non-PTY monitor in an ordinary private session.
 * Only this test image is executed. Link the configured exec and
 * suspend_parent objects for the actual cleanup and job-control paths. */
#include <config.h>
#include <sys/resource.h>
#include <sys/wait.h>
#ifdef __APPLE__
#include <util.h>
#include <mach-o/dyld.h>
#else
#include <pty.h>
#endif
#include "exec_nopty.c"

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL line %d, %s\n", __LINE__, #expr); \
    _exit(1); \
} } while (0)

int io_fds[6];
static int transitions[2];
static unsigned count;
/* Cross a 1024-bit fd_set boundary in the Darwin pselect backend. */
enum { HIGH_FD = 1056 };
static const char *image = "/proc/self/exe";

void
log_suspend(void *closure, int signo)
{
    struct exec_closure *ec = closure;
    CHECK(count < 2 && ec->cmnd_pid > 0 && ec->cstat->type == CMD_INVALID);
    transitions[count++] = signo;
}

void log_winchange(struct exec_closure *ec, unsigned int rows, unsigned int cols) { abort(); }
void intercept_cleanup(struct exec_closure *ec) { CHECK(!ec->intercept); }
bool exec_ptrace_stopped(pid_t pid, int status, void *data) { abort(); }

static int
command(int signo, int writer)
{
    CHECK(fcntl(writer, F_GETFD) == -1 && errno == EBADF);
    if (signo == SIGSTOP || signo == SIGTSTP) {
        CHECK(getpgrp() == getppid());
        CHECK(raise(signo) == 0);
    } else {
        int fd = open("/dev/tty", O_RDWR | O_CLOEXEC);
        CHECK(fd >= 0 && getpgrp() == getpid() && tcgetpgrp(fd) == getppid());
        if (signo == SIGTTIN) {
            char line[2];
            CHECK(read(fd, line, 2) == 2 && !memcmp(line, "X\n", 2));
        } else {
            CHECK(signo == SIGTTOU && tcsetpgrp(fd, getpgrp()) == 0);
        }
        CHECK(tcgetpgrp(fd) == getpgrp() && close(fd) == 0);
    }
    return 37;
}

static void
monitor(int signo)
{
    bool tty = signo == SIGTTIN || signo == SIGTTOU;
    int master = -1, slave = -1;
    if (tty) {
        CHECK(setsid() == getpid());
        CHECK(openpty(&master, &slave, NULL, NULL, NULL) == 0);
        CHECK(ioctl(slave, TIOCSCTTY, 0) == 0 && tcgetpgrp(slave) == getpid());
        if (signo == SIGTTIN)
            CHECK(write(master, "X\n", 2) == 2);
    } else {
        CHECK(setpgid(0, 0) == 0 && getpgrp() == getpid());
        CHECK(open("/dev/tty", O_RDWR) == -1 && errno == ENXIO);
    }
    struct command_details details = { 0 };
    struct user_details user = { 0 };
    struct command_status status = { CMD_INVALID, 0 };
    struct exec_closure ec;
    memset(io_fds, -1, sizeof(io_fds));
    init_exec_closure(&ec, &status, &details, &user);
    struct sudo_event_base *base = sudo_ev_base_alloc();
    CHECK(base != NULL);
    int errpipe[2];
    CHECK(pipe2(errpipe, O_CLOEXEC) == 0);
    int high = fcntl(errpipe[0], F_DUPFD_CLOEXEC, HIGH_FD);
    CHECK(high >= HIGH_FD && close(errpipe[0]) == 0);
    sigset_t blocked, old;
    CHECK(sigfillset(&blocked) == 0 && sigprocmask(SIG_BLOCK, &blocked, &old) == 0);
    pid_t pid = fork();
    CHECK(pid >= 0);
    if (!pid) {
        if (tty) {
            CHECK(close(master) == 0 && close(slave) == 0);
            CHECK(setpgid(0, 0) == 0);
        }
        CHECK(close(high) == 0 && sigprocmask(SIG_SETMASK, &old, NULL) == 0);
        char args[32];
        snprintf(args, sizeof(args), "%d:%d", signo, errpipe[1]);
        execl(image, image, "--child", args, NULL);
        _exit(99);
    }
    CHECK(close(errpipe[1]) == 0);
    ec.cmnd_pid = pid;
    init_exec_events(&ec, base, high);
    CHECK(ec.sigchld_event != NULL);
#ifdef SIGINFO
    CHECK(ec.siginfo_event != NULL);
#endif
    CHECK(sigprocmask(SIG_SETMASK, &old, NULL) == 0);
    CHECK(sudo_ev_dispatch(base) == 0 && !sudo_ev_got_break(base));
    CHECK(ec.cmnd_pid == -1 && status.type == CMD_WSTATUS);
    CHECK(WIFEXITED(status.val) && WEXITSTATUS(status.val) == 37);
    CHECK(waitpid(-1, NULL, WNOHANG) == -1 && errno == ECHILD);
    CHECK(fcntl(high, F_GETFD) == -1 && errno == EBADF);
    if (tty)
        CHECK(count == 0 && tcgetpgrp(slave) == pid);
    else
        CHECK(count == 2 && transitions[0] == signo && transitions[1] == SIGCONT);
    free_exec_closure(&ec);
    _exit(0);
}

int
main(int argc, char **argv)
{
    CHECK(getuid() != 0 && geteuid() == getuid());
    if (argc == 3 && !strcmp(argv[1], "--child")) {
        int signo, writer;
        CHECK(sscanf(argv[2], "%d:%d", &signo, &writer) == 2);
        return command(signo, writer);
    }
    CHECK(argc == 1);
    struct rlimit limit;
    CHECK(getrlimit(RLIMIT_NOFILE, &limit) == 0 && limit.rlim_max > HIGH_FD);
    if (limit.rlim_cur <= HIGH_FD) {
        limit.rlim_cur = HIGH_FD + 1;
        CHECK(setrlimit(RLIMIT_NOFILE, &limit) == 0);
    }
#ifdef __APPLE__
    char path[PATH_MAX];
    uint32_t size = sizeof(path);
    CHECK(_NSGetExecutablePath(path, &size) == 0 && path[0] == '/');
    image = path;
#endif
    const int stops[] = { SIGSTOP, SIGTSTP, SIGTTIN, SIGTTOU };
    sigset_t set;
    CHECK(sigemptyset(&set) == 0 && sigprocmask(SIG_SETMASK, &set, NULL) == 0);
    CHECK(signal(SIGCHLD, SIG_DFL) != SIG_ERR);
    for (unsigned i = 1; i < sizeof(stops) / sizeof(stops[0]); i++)
        CHECK(signal(stops[i], SIG_DFL) != SIG_ERR);
    pid_t leader = fork();
    CHECK(leader >= 0);
    int status;
    if (leader) {
        CHECK(waitpid(leader, &status, 0) == leader && status == 0);
        return 0;
    }
    alarm(25);
    CHECK(setsid() == getpid());
    for (unsigned i = 0; i < sizeof(stops) / sizeof(stops[0]); i++) {
        pid_t worker = fork();
        CHECK(worker >= 0);
        if (!worker)
            monitor(stops[i]);
        CHECK(waitpid(worker, &status, WUNTRACED) == worker);
        if (i < 2) {
            CHECK(WIFSTOPPED(status) && WSTOPSIG(status) == stops[i]);
            CHECK(getpgid(worker) == worker && killpg(worker, SIGCONT) == 0);
            CHECK(waitpid(worker, &status, WUNTRACED) == worker);
        }
        CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    }
    return 0;
}
