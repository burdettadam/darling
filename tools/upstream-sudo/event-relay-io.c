/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Linux x86_64 host bridge for test-event-relay.sh. Reads and writes
 * cross Darling. Thread cancellation, sockets and BPF devices are absent. */
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <darling/emulation/xnu_syscall/bsd/impl/unistd/read.h>
#include <darling/emulation/xnu_syscall/bsd/impl/unistd/write.h>
#include <darling/emulation/xnu_syscall/bsd/impl/network/sendto.h>

volatile int bpf_device_fd_count;

int
bpf_device_read(int fd, void *buf, size_t len, long *result)
{
    abort();
}

int
bpf_device_write(int fd, const void *buf, int len, long *result)
{
    abort();
}

/* No fixture descriptor should have SO_NOSIGPIPE set. */
long
sys_sendto(int fd, const void *buf, unsigned long len, int flags, const void *addr, int addrlen)
{
    abort();
}

long
sys_sendto_nocancel(int fd, const void *buf, unsigned long len, int flags, const void *addr, int addrlen)
{
    abort();
}

bool
pthread_testcancel_presyscall(void)
{
    return false;
}

/* These fixtures are single-threaded in each process. Record the raw
 * read separately from any follow-up terminal queries in sys_read. */
static long native_result;
static bool master;
int relay_again_fd = -1, relay_eof_fd = -1;

long
linux_syscall(long a, long b, long c, long d, long e, long f, int nr)
{
    if (nr != SYS_ioctl && nr != SYS_getpgid)
        abort();
    long rc = syscall(nr, a, b, c, d, e, f);
    if (nr == SYS_ioctl && (unsigned int)b == TIOCGPTN && rc == 0)
        master = true;
    return rc < 0 ? -errno : rc;
}

long
pthread_cancelable_syscall_restart(long a, long b, long c, long d, long e, long f, int nr)
{
    if (nr != SYS_read && nr != SYS_write)
        abort();
    long rc = syscall(nr, a, b, c);
    native_result = rc < 0 ? -errno : rc;
    return native_result;
}

long relay_stdout_result;

ssize_t
__wrap_write(int fd, const void *buf, size_t len)
{
    int saved = errno;
    if (len > INT_MAX)
        abort();
    native_result = LONG_MIN;
    long rc = sys_write(fd, buf, (int)len);
    if (fd == STDOUT_FILENO)
        relay_stdout_result = rc;
    /* The only differing errno expected here is Darwin EAGAIN. */
    if (rc != (native_result == -EAGAIN ? -35 : native_result))
        abort();
    if (rc >= 0) {
        errno = saved;
        return rc;
    }
    if (native_result != -EAGAIN && native_result != -EPIPE &&
        native_result != -EIO && native_result != -EINTR && native_result != -EBADF)
        abort();
    errno = (int)-native_result;
    return -1;
}

ssize_t
__wrap_read(int fd, void *buf, size_t len)
{
    int saved = errno;
    master = false;
    native_result = 0;
    long rc = sys_read(fd, buf, len);
    if (rc == 0 && native_result == -EIO && master)
        relay_eof_fd = fd;
    if (rc >= 0) {
        errno = saved;
        return rc;
    }
    /* Return the guest result in the host libc ABI used by sudo. */
    if (rc == -35 && native_result == -EAGAIN) { /* Darwin EAGAIN is 35. */
        relay_again_fd = fd;
        errno = EAGAIN;
    } else if (rc == -EIO || rc == -EINTR || rc == -EBADF) {
        errno = -rc;
    } else {
        abort();
    }
    return -1;
}

/* A fortified glibc call can reach __read_chk directly, especially in
 * sanitizer builds. Keep its object-size check before dispatch. */
ssize_t
__wrap___read_chk(int fd, void *buf, size_t len, size_t capacity)
{
    if (len > capacity)
        abort();
    return __wrap_read(fd, buf, len);
}
