/*
 * Link like event-timers.c against unmodified libsudo_util. Run as an
 * ordinary process under a five-second external timeout. No command exec.
 */
#include <config.h>
#include <errno.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>

#include <sudo_compat.h>
#include <sudo_event.h>

struct child_check {
    pid_t pid;
    bool stopped, exited, failed;
};

static pid_t
wait_child(pid_t child, int *status, int options)
{
    pid_t pid;

    do {
        pid = waitpid(child, status, options);
    } while (pid == -1 && errno == EINTR);
    return pid;
}

static void
child_event(int signo, int what, void *closure)
{
    struct sudo_ev_siginfo_container *sc = closure;
    struct child_check *check = sc->closure;
    int status;
    pid_t pid;

    if (signo != SIGCHLD || what != SUDO_EV_SIGINFO || !sc->siginfo ||
        sc->siginfo->si_signo != SIGCHLD || sc->siginfo->si_pid != check->pid) {
        check->failed = true;
        return;
    }

    /* Match exec_monitor.c. A continuation can generate a notification
       with no waitable status, or coalesce with the final exit. */
    pid = wait_child(check->pid, &status, WUNTRACED | WNOHANG);
    if (pid == 0)
        return;
    if (pid != check->pid) {
        check->failed = true;
        return;
    }
    if (WIFSTOPPED(status)) {
        if (check->stopped || WSTOPSIG(status) != SIGSTOP ||
            kill(pid, SIGCONT) == -1)
            check->failed = true;
        else
            check->stopped = true;
    } else {
        check->exited = true;
        check->failed = !check->stopped || !WIFEXITED(status) ||
            WEXITSTATUS(status) != 37;
    }
}

static void
deadline(int fd, int what, void *closure)
{
    struct child_check *check = closure;

    (void)fd;
    (void)what;
    check->failed = true;
}

int
main(void)
{
    const struct timespec limit = { 3, 0 };
    struct child_check check = { 0 };
    struct sudo_event_base *base = sudo_ev_base_alloc();
    struct sudo_event *event = sudo_ev_alloc(SIGCHLD, SUDO_EV_SIGINFO,
        child_event, &check);
    struct sudo_event *timer = sudo_ev_alloc(-1, 0, deadline, &check);
    int result = 1;

    if (!base || !event || !timer || sudo_ev_add(base, event, NULL, false) == -1 ||
        sudo_ev_add(base, timer, &limit, false) == -1)
        goto done;
    check.pid = fork();
    if (check.pid == -1)
        goto done;
    if (check.pid == 0)
        _exit(raise(SIGSTOP) == 0 ? 37 : 1);

    while (!check.exited && !check.failed) {
        if (sudo_ev_loop(base, SUDO_EVLOOP_ONCE) != 0)
            check.failed = true;
    }
    if (!check.exited) {
        /* Release a stopped child even if notification delivery failed. */
        if (wait_child(check.pid, NULL, WNOHANG) == 0) {
            if (kill(check.pid, SIGKILL) == -1 ||
                wait_child(check.pid, NULL, 0) != check.pid)
                perror("child cleanup");
        }
    } else if (!check.failed && wait_child(check.pid, NULL, WNOHANG) == -1 &&
        errno == ECHILD) {
        result = 0;
    }
done:
    if (timer)
        sudo_ev_free(timer);
    if (event)
        sudo_ev_free(event);
    if (base)
        sudo_ev_base_free(base);
    printf("%s SIGCHLD stopped=%d exited=%d\n",
        result ? "FAIL" : "PASS", check.stopped, check.exited);
    return result;
}
