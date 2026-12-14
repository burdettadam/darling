/* SPDX-License-Identifier: GPL-3.0-or-later
 * Linux host boundary for sudo's monitor. Only ordinary direct children
 * and the two wait options used by these callbacks are supported. */
#include <errno.h>
#include <stdbool.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#include <darling/emulation/conversion/process/wait4.h>
#include <darling/emulation/xnu_syscall/bsd/impl/misc/ptrace.h>
#include <darling/emulation/xnu_syscall/bsd/impl/process/wait4.h>

static pid_t observed;
static long native_result;
static int stops, exits, live, reaped, exit_code;

bool pthread_testcancel_presyscall(void) { return false; }
bool ptrace_has_tracee(int pid) { return false; }
long ptrace_wait_tracee(int pid, int *status, int nohang)
{
    if (native_result != -ECHILD || pid != observed)
        abort();
    return -ECHILD;
}
long ptrace_wait_tracee_stop(int pid, int *status) { abort(); }
void ptrace_forget_tracee(int pid) { if (pid != observed) abort(); }
int dserver_rpc_stopped_at_start(int pid, bool *value) { abort(); }
#ifndef DARLING_TEST_PUBLIC_PATH_QUERIES
/* The selected retry fixture already supplies this entry point. */
long linux_syscall(long a, long b, long c, long d, long e, long f, int nr) { abort(); }
#endif

long
pthread_cancelable_syscall_restart(long a, long b, long c, long d, long e, long f, int nr)
{
    if (nr != SYS_wait4 || a != observed || d != 0)
        abort();
    long result = syscall(nr, a, b, c, d);
    native_result = result < 0 ? -errno : result;
    return native_result;
}

pid_t
monitor_waitpid(pid_t child, int *status, int options)
{
    if (child <= 0 || (observed && observed != child) || (options & ~(WNOHANG | WUNTRACED)))
        abort();
    observed = child;
    int flags = (options & WNOHANG ? BSD_WNOHANG : 0) |
                (options & WUNTRACED ? BSD_WUNTRACED : 0);
    native_result = -EINVAL;
    long rc = sys_wait4(child, status, flags, NULL);
    if (rc != native_result)
        abort();
    if (rc < 0) {
        /* Both ABIs use 4 for EINTR and 10 for ECHILD. */
        if (rc == -ECHILD)
            reaped++;
        else if (rc != -EINTR)
            abort();
        errno = -rc;
        return -1;
    }
    if (rc == 0) {
        if (!status)
            live++;
    } else if (rc != child || !status || !(options & WUNTRACED)) {
        abort();
    } else if (*status == ((SIGTTIN << 8) | 0x7f)) {
        /* Darwin and Linux both encode the background read stop this way. */
        stops++;
    } else if (*status == 0 || *status == (1 << 8)) {
        exits++;
        exit_code = *status >> 8;
    } else {
        abort();
    }
    return rc;
}

bool
monitor_wait_verified(pid_t child, bool retry)
{
    bool ok = observed == child && exits == 1 && reaped == 1 &&
        exit_code == (retry ? 0 : 1) && stops == (retry ? 1 : 0) &&
        (!retry || live >= 2);
    observed = stops = exits = live = reaped = exit_code = 0;
    return ok;
}
