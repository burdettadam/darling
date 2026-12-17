// Host-side test of mldr's native fork callback: a failed fork is reported as a
// negative errno, the child-side resets run only in the child, and the child never
// gets a copy of the socket bitmap taken while another thread was changing it.
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/uio.h>
#include <sys/wait.h>
#include "socket_bitmap.h"
#include "elfcalls/elfcalls.h"
#include "elfcalls/native_fork.h"

_Static_assert(offsetof(struct arm64_elf_calls, guest_hwcap) ==
	offsetof(struct elf_calls, selected_runtime_root) + sizeof(void*), "keep the ARM64 callback offset");
_Static_assert(sizeof(struct arm64_elf_calls) == offsetof(struct elf_calls, native_fork_with_child_handle),
	"emulated table must end before the native fork callbacks");

#define HIGHEST 1023
#define STRESS_FORKS 200

static socket_bitmap_t bitmap = {
	.mutex = PTHREAD_MUTEX_INITIALIZER,
	.highest = HIGHEST,
};

static int thread_resets;

struct foreign_receipt { int channel; int result; };
static void* receive_from_foreign_thread(void* opaque)
{
	struct foreign_receipt* receipt = opaque;
	receipt->result = __mldr_native_fork_child_pidfd(receipt->channel);
	return NULL;
}
static void* cancel_from_foreign_thread(void* opaque)
{
	struct foreign_receipt* receipt = opaque;
	receipt->result = __mldr_native_fork_cancel_child_handle(receipt->channel);
	return NULL;
}
static void fail(const char* message);
int __mldr_test_receive_child(int socket, pid_t expected);

static void test_child_sender_binding(void)
{
	int pair[2];
	if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair)) fail("sender socketpair");
	int enabled = 1;
	if (setsockopt(pair[0], SOL_SOCKET, SO_PASSCRED, &enabled, sizeof(enabled))) fail("sender credentials");
	int fd = syscall(SYS_pidfd_open, getpid(), 0);
	if (fd < 0) fail("sender pidfd");
	char byte = 'P';
	struct iovec iov = { &byte, 1 };
	union { struct cmsghdr align; char data[CMSG_SPACE(sizeof(int))]; } control = {0};
	struct msghdr msg = { .msg_iov = &iov, .msg_iovlen = 1,
		.msg_control = control.data, .msg_controllen = sizeof(control.data) };
	struct cmsghdr* header = CMSG_FIRSTHDR(&msg);
	header->cmsg_level = SOL_SOCKET; header->cmsg_type = SCM_RIGHTS;
	header->cmsg_len = CMSG_LEN(sizeof(fd));
	memcpy(CMSG_DATA(header), &fd, sizeof(fd));
	if (sendmsg(pair[1], &msg, 0) != 1 ||
		__mldr_test_receive_child(pair[0], getpid() + 1) != -EPROTO)
		fail("foreign sender must not satisfy the returned fork PID");
	int duplicates[2] = {fd, fd};
	header->cmsg_len = CMSG_LEN(sizeof(duplicates));
	memcpy(CMSG_DATA(header), duplicates, sizeof(duplicates));
	if (sendmsg(pair[1], &msg, 0) != 1 ||
		__mldr_test_receive_child(pair[0], getpid()) != -EPROTO)
		fail("multiple received descriptors must be refused");
	close(fd); close(pair[0]); close(pair[1]);
}

// The same hooks mldr.c provides for its own bitmap.
void __mldr_socket_bitmap_prefork(void) { socket_bitmap_fork_prepare(&bitmap); }
void __mldr_socket_bitmap_postfork_parent(void) { socket_bitmap_fork_parent(&bitmap); }
void __mldr_socket_bitmap_postfork_child(void) { socket_bitmap_fork_child(&bitmap); }
void __mldr_thread_postfork_child(void) { thread_resets++; }

static void fail(const char* message)
{
	printf("FAIL: %s\n", message);
	exit(1);
}

static int bitmap_unlocked(void)
{
	if (pthread_mutex_trylock(&bitmap.mutex) != 0)
		return 0;
	pthread_mutex_unlock(&bitmap.mutex);
	return 1;
}

static int wait_for(pid_t pid)
{
	int status;

	if (waitpid(pid, &status, 0) != pid)
		fail("waitpid");
	return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}

static void test_success(void)
{
	pid_t pid = __mldr_native_fork();

	if (pid < 0)
		fail("fork failed");
	if (pid == 0)
		_exit(thread_resets == 1 && bitmap_unlocked() ? 0 : 1);

	if (wait_for(pid) != 0)
		fail("the child was not reset, or inherited a locked bitmap");
	if (thread_resets != 0)
		fail("the child reset ran in the parent");
	if (!bitmap_unlocked())
		fail("the parent's bitmap stayed locked");
}

static void test_failure(void)
{
	pid_t pid = fork();

	if (pid < 0)
		fail("fork failed");
	if (pid == 0)
	{
		// Make every way of creating a process fail with EAGAIN, in this disposable child only.
		struct sock_filter filters[] = {
			BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
#ifdef __NR_fork
			BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_fork, 0, 1),
			BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EAGAIN),
#endif
			BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_clone, 0, 1),
			BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EAGAIN),
#ifdef __NR_clone3
			BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_clone3, 0, 1),
			BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EAGAIN),
#endif
			BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
		};
		struct sock_fprog program = { sizeof(filters) / sizeof(filters[0]), filters };

		if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0 || prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program) != 0)
			_exit(77);

		int result = __mldr_native_fork();
		if (result != -EAGAIN)
		{
			printf("native fork returned %d instead of %d\n", result, -EAGAIN);
			_exit(1);
		}
		int channel = 42;
		if (__mldr_native_fork_with_child_handle(&channel) != -EAGAIN || channel != -1)
			_exit(1);
		int initial[2], replacement[2];
		if (socketpair(AF_UNIX, SOCK_SEQPACKET, 0, initial) ||
				socketpair(AF_UNIX, SOCK_SEQPACKET, 0, replacement))
			_exit(1);
		channel = 42;
		if (__mldr_native_fork_with_child_resources(&channel, initial[1], replacement[1]) != -EAGAIN ||
				channel != -1 || fcntl(initial[1], F_GETFD) != -1 || errno != EBADF ||
				fcntl(replacement[1], F_GETFD) != -1 || errno != EBADF)
			_exit(1);
		close(initial[0]); close(replacement[0]);
		_exit(thread_resets == 0 && bitmap_unlocked() ? 0 : 1);
	}

	int status = wait_for(pid);
	if (status == 77)
		printf("SKIP: cannot install a seccomp filter, failed fork not tested\n");
	else if (status != 0)
		fail("a failed fork was not reported as -EAGAIN with the bitmap unlocked");
}

static int parent_callbacks, child_callbacks, exit_in_callback, exhaust_fds;
static void after_parent(void) { ++parent_callbacks; }
static void after_child(void)
{
	if (exit_in_callback)
		_exit(42);
	if (exhaust_fds && setrlimit(RLIMIT_NOFILE, &(struct rlimit){0, 0}) != 0)
		_exit(43);
	++child_callbacks;
}

static void test_child_handle(void)
{
	int channel, gate[2];
	if (pthread_atfork(NULL, after_parent, after_child) || pipe(gate))
		fail("install fork callback or create gate");
	if (__mldr_native_fork_with_child_handle(NULL) != -EINVAL)
		fail("missing channel output");
	int pid = __mldr_native_fork_with_child_handle(&channel);
	if (pid < 0)
		fail("fork with child handle");
	if (pid == 0) {
		char byte;
		close(gate[1]);
		_exit(channel == -1 && child_callbacks == 1 && thread_resets == 1 && bitmap_unlocked() &&
			read(gate[0], &byte, 1) == 1 ? 0 : 1);
	}
	close(gate[0]);
	if (parent_callbacks != 1 || child_callbacks || !bitmap_unlocked() ||
			fcntl(channel, F_GETFD) != FD_CLOEXEC)
		fail("parent callback, bitmap or channel flags");
	// A second fork must discard the earlier reader even on the legacy path.
	int sibling = __mldr_native_fork();
	if (!sibling)
		_exit(fcntl(channel, F_GETFD) == -1 && errno == EBADF ? 0 : 1);
	if (sibling < 0 || wait_for(sibling))
		fail("unrelated child kept the handle channel");
	struct foreign_receipt foreign = { .channel = channel, .result = 0 };
	pthread_t receiver;
	if (pthread_create(&receiver, NULL, receive_from_foreign_thread, &foreign) ||
		pthread_join(receiver, NULL) || foreign.result != -EPERM ||
		fcntl(channel, F_GETFD) != FD_CLOEXEC)
		fail("a different native thread must not consume the issuer's child handle");
	int handle = __mldr_native_fork_child_pidfd(channel);
	if (handle < 0 || fcntl(handle, F_GETFD) != FD_CLOEXEC ||
			fcntl(channel, F_GETFD) != -1 || errno != EBADF ||
			__mldr_native_fork_child_pidfd(channel) != -EBADF)
		fail("expected one CLOEXEC pidfd and consumption of the channel");
	struct pollfd watch = { .fd = handle, .events = POLLIN };
	if (poll(&watch, 1, 0) != 0 || write(gate[1], "x", 1) != 1 || wait_for(pid) ||
			poll(&watch, 1, 1000) != 1 || !(watch.revents & POLLIN))
		fail("child lifetime did not track the gated child");
	close(gate[1]);
	close(handle);

	pid = __mldr_native_fork_with_child_handle(&channel);
	if (!pid) _exit(0);
	if (pid < 0) fail("fork for channel cancellation");
	foreign = (struct foreign_receipt){ .channel = channel, .result = 0 };
	if (pthread_create(&receiver, NULL, cancel_from_foreign_thread, &foreign) ||
		pthread_join(receiver, NULL) || foreign.result != -EPERM ||
		__mldr_native_fork_cancel_child_handle(channel) != 0 ||
		fcntl(channel, F_GETFD) != -1 || errno != EBADF || wait_for(pid) != 0)
		fail("only the issuer cancels an unused channel without waiting for publication");

	exit_in_callback = 1;
	pid = __mldr_native_fork_with_child_handle(&channel);
	exit_in_callback = 0;
	if (pid <= 0 || wait_for(pid) != 42 || __mldr_native_fork_child_pidfd(channel) != -EPIPE)
		fail("early callback exit must give the parent EOF");

	exhaust_fds = 1;
	pid = __mldr_native_fork_with_child_handle(&channel);
	if (!pid)
		_exit(0);
	exhaust_fds = 0;
	if (pid < 0 || wait_for(pid) != 127 || __mldr_native_fork_child_pidfd(channel) != -EPIPE)
		fail("failed pidfd publication must exit before check-in and give the parent EOF");
	pid = __mldr_native_fork();
	if (!pid) {
		if (setrlimit(RLIMIT_NOFILE, &(struct rlimit){0, 0}) != 0)
			_exit(1);
		_exit(__mldr_native_fork_with_child_handle(&channel) == -EMFILE &&
			channel == -1 && bitmap_unlocked() ? 0 : 1);
	}
	if (pid < 0 || wait_for(pid))
		fail("channel allocation failure must release the bitmap");
}

static void* fork_and_reap(void* unused)
{
	(void)unused;
	for (int i = 0; i < 12; ++i) {
		int channel;
		pid_t child = __mldr_native_fork_with_child_handle(&channel);
		if (child == 0)
			_exit(0);
		if (child < 0 || wait_for(child) != 0)
			fail("concurrent fork");
		// Receipt must still work after waitpid has released the numeric PID.
		int handle = __mldr_native_fork_child_pidfd(channel);
		struct pollfd watch = { .fd = handle, .events = POLLIN };
		if (handle < 0 || poll(&watch, 1, 1000) != 1 || !(watch.revents & POLLIN))
			fail("post-reap pidfd");
		close(handle);
	}
	return NULL;
}

static void test_concurrent_handles(void)
{
	pthread_t thread;
	if (pthread_create(&thread, NULL, fork_and_reap, NULL))
		fail("create concurrent fork thread");
	fork_and_reap(NULL);
	pthread_join(thread, NULL);
}

static int ready_pipe[2];

static void* update_slowly(void* arg)
{
	(void) arg;

	pthread_mutex_lock(&bitmap.mutex);
	bitmap.next_index = 1;
	if (write(ready_pipe[1], "x", 1) != 1)
		fail("write");
	usleep(200 * 1000);
	bitmap.next_index = 0;
	pthread_mutex_unlock(&bitmap.mutex);
	return NULL;
}

// A fork that starts while another thread is changing the bitmap must wait for it to finish.
static void test_waits_for_update(void)
{
	pthread_t thread;
	char byte;

	if (pipe(ready_pipe) != 0)
		fail("pipe");
	if (pthread_create(&thread, NULL, update_slowly, NULL) != 0)
		fail("pthread_create");
	if (read(ready_pipe[0], &byte, 1) != 1)
		fail("read");

	pid_t pid = __mldr_native_fork();
	if (pid < 0)
		fail("fork failed");
	if (pid == 0)
		_exit(bitmap.next_index == 0 && bitmap_unlocked() ? 0 : 1);

	if (wait_for(pid) != 0)
		fail("the child got a copy of the bitmap in the middle of an update");
	pthread_join(thread, NULL);
	close(ready_pipe[0]);
	close(ready_pipe[1]);
}

static volatile int stop_churning;

static void* churn(void* arg)
{
	(void) arg;

	while (!stop_churning)
	{
		int fds[8];
		for (int i = 0; i < 8; i++)
			fds[i] = socket_bitmap_get(&bitmap);
		for (int i = 0; i < 8; i++)
			if (fds[i] >= 0)
				socket_bitmap_put(&bitmap, fds[i]);
	}
	return NULL;
}

// Forks while two threads keep taking and releasing descriptors. Each child must be able
// to take a descriptor itself; with an inherited locked mutex it would hang until the alarm.
static void test_stress(void)
{
	pthread_t threads[2];

	for (int i = 0; i < 2; i++)
		if (pthread_create(&threads[i], NULL, churn, NULL) != 0)
			fail("pthread_create");

	for (int i = 0; i < STRESS_FORKS; i++)
	{
		pid_t pid = __mldr_native_fork();
		if (pid < 0)
			fail("fork failed");
		if (pid == 0)
		{
			alarm(5);
			int fd = socket_bitmap_get(&bitmap);
			_exit(fd >= 0 && fd <= HIGHEST ? 0 : 1);
		}
		if (wait_for(pid) != 0)
			fail("a child could not use the socket bitmap after fork");
	}

	stop_churning = 1;
	for (int i = 0; i < 2; i++)
		pthread_join(threads[i], NULL);
}

static int ptrace_scope(void)
{
	FILE* f = fopen("/proc/sys/kernel/yama/ptrace_scope", "r");
	int scope = -1;

	if (f == NULL)
		return -1;
	if (fscanf(f, "%d", &scope) != 1)
		scope = -1;
	fclose(f);
	return scope;
}

// With Yama's ptrace_scope 1, only an ancestor or a process the target named
// as its ptracer may read its memory. darlingserver is neither, so the child
// of a native fork must name every process as its ptracer, as mldr does at
// startup. A sibling (not an ancestor) checks that it can read the child.
static void test_ptracer(void)
{
	static volatile int marker = 0x5a5aa5a5;
	int ready[2], done[2];
	char byte;

	if (ptrace_scope() != 1)
	{
		printf("SKIP: Yama ptrace_scope is not 1, ptracer renewal not tested\n");
		return;
	}
	if (pipe(ready) != 0 || pipe(done) != 0)
		fail("pipe");

	pid_t child = __mldr_native_fork();
	if (child < 0)
		fail("fork failed");
	if (child == 0)
	{
		if (write(ready[1], "x", 1) != 1 || read(done[0], &byte, 1) != 1)
			_exit(1);
		_exit(0);
	}
	if (read(ready[0], &byte, 1) != 1)
		fail("read");

	pid_t sibling = fork();
	if (sibling < 0)
		fail("fork failed");
	if (sibling == 0)
	{
		int value = 0;
		struct iovec local = { &value, sizeof(value) };
		struct iovec remote = { (void*) &marker, sizeof(marker) };

		if (process_vm_readv(child, &local, 1, &remote, 1, 0) != sizeof(value))
			_exit(1);
		_exit(value == marker ? 0 : 2);
	}

	int status = wait_for(sibling);
	if (write(done[1], "x", 1) != 1)
		fail("write");
	wait_for(child);
	if (status != 0)
		fail("a non-ancestor could not read the memory of a native fork child");
}

int main(void)
{
	int invalid[2];
	if (socketpair(AF_UNIX, SOCK_SEQPACKET, 0, invalid)) fail("invalid argument pair");
	if (__mldr_native_fork_with_child_resources(NULL, invalid[0], invalid[1]) != -EINVAL ||
			__mldr_native_fork_with_child_resources(&invalid[0], invalid[1], invalid[1]) != -EINVAL ||
			fcntl(invalid[0], F_GETFD) < 0 || fcntl(invalid[1], F_GETFD) < 0)
		fail("invalid resource ownership");
	close(invalid[0]); close(invalid[1]);
	int initial[2], replacement[2], channel = -1;
	if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, initial) ||
			socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, replacement))
		fail("resource socketpair");
	int child = __mldr_native_fork_with_child_resources(&channel, initial[1], replacement[1]);
	if (child < 0) fail("resource fork");
	if (child == 0) {
		if (fcntl(initial[1], F_GETFD) < 0 || fcntl(replacement[1], F_GETFD) < 0 ||
				write(initial[1], "i", 1) != 1 || write(replacement[1], "r", 1) != 1)
			_exit(1);
		_exit(0);
	}
	if (fcntl(initial[1], F_GETFD) != -1 || errno != EBADF ||
			fcntl(replacement[1], F_GETFD) != -1 || errno != EBADF)
		fail("parent retained child endpoints");
	char byte;
	if (read(initial[0], &byte, 1) != 1 || byte != 'i' ||
			read(replacement[0], &byte, 1) != 1 || byte != 'r' || wait_for(child) != 0)
		fail("child resource endpoints did not survive");
	close(initial[0]); close(replacement[0]);
	int pidfd = __mldr_native_fork_child_pidfd(channel);
	if (pidfd < 0) fail("resource child receipt");
	close(pidfd);
	test_success();
	test_failure();
	test_waits_for_update();
	test_stress();
	test_ptracer();
	test_child_handle();
	test_child_sender_binding();
	test_concurrent_handles();

	printf("PASS\n");
	return 0;
}
