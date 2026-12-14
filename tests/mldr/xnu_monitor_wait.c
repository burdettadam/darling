/* SPDX-License-Identifier: GPL-3.0-or-later
 * Linux host boundary for sudo's monitor. Only ordinary direct children
 * and the two wait options used by these callbacks are supported. */
#include <errno.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#include <darling/emulation/conversion/process/wait4.h>
#include <darling/emulation/xnu_syscall/bsd/impl/misc/ptrace.h>
#include <darling/emulation/xnu_syscall/bsd/impl/process/wait4.h>
/* Include the guest declarations after glibc. The signal mask is always NULL. */
#undef linux
#undef __sigset_t_defined
#include <darling/emulation/xnu_syscall/bsd/impl/select/pselect.h>

static pid_t observed;
static long native_result;
static int stops, exits, live, reaped, exit_code;
static bool error_ready, channel_read, channel_write, immediate;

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
long linux_syscall(long a, long b, long c, long d, long e, long f, int nr)
{
    if (nr != SYS_getpid && nr != SYS_process_vm_readv && nr != SYS_process_vm_writev)
        abort();
    long rc = syscall(nr, a, b, c, d, e, f);
    return rc < 0 ? -errno : rc;
}
#endif

long
pthread_cancelable_syscall_restart(long a, long b, long c, long d, long e, long f, int nr)
{
    if (nr == SYS_pselect6) {
        long rc = syscall(nr, a, b, c, d, e, f);
        return rc < 0 ? -errno : rc;
    }
    if (nr != SYS_wait4 || a != observed || d != 0)
        abort();
    long result = syscall(nr, a, b, c, d);
    native_result = result < 0 ? -errno : result;
    return native_result;
}

/* sudo's select backend passes two dynamically sized sets. Linux x86_64
 * and Darwin x86_64 share the bit order but round to different widths. */
int
__wrap_pselect(int nfds, fd_set *r, fd_set *w, fd_set *except,
               const struct timespec *timeout, const sigset_t *mask)
{
    if (nfds <= 0 || nfds > FD_SETSIZE || !r || !w || except || mask)
        abort();
    size_t bytes = bsd_fd_set_bytes(nfds);
    size_t words = bytes / sizeof(uint32_t);
    uint32_t input[words + 1], output[words + 1];
    memcpy(input, r, bytes);
    memcpy(output, w, bytes);
    input[words] = output[words] = 0x5a17beef;
    struct bsd_timespec ts;
    if (timeout) {
        ts.tv_sec = timeout->tv_sec;
        ts.tv_nsec = timeout->tv_nsec;
        if (!ts.tv_sec && !ts.tv_nsec)
            immediate = true;
    }
    long rc = sys_pselect(nfds, input, output, NULL, timeout ? &ts : NULL, NULL);
    if (input[words] != 0x5a17beef || output[words] != 0x5a17beef)
        abort();
    if (rc < 0) {
        if (rc != -EINTR)
            abort();
        errno = EINTR;
        return -1;
    }
    int ready = 0;
    for (int fd = 0; fd < nfds; ++fd) {
        uint32_t bit = 1u << (fd % 32);
        if (input[fd / 32] & bit) {
            if (!FD_ISSET(fd, r)) abort();
            if (fd >= 32 && fd < 64) error_ready = true;
            if (fd >= 64) channel_read = true;
            ++ready;
        }
        if (output[fd / 32] & bit) {
            if (!FD_ISSET(fd, w)) abort();
            if (fd >= 64) channel_write = true;
            ++ready;
        }
    }
    if (ready != rc)
        abort();
    memcpy(r, input, bytes);
    memcpy(w, output, bytes);
    return rc;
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
        error_ready && (!retry || (live >= 2 && channel_read && channel_write && immediate));
    error_ready = channel_read = channel_write = immediate = false;
    observed = stops = exits = live = reaped = exit_code = 0;
    return ok;
}
