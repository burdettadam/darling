// Copyright (C) 2026 Lubos Dolezel
//
// posix_spawn() returns once the new program has replaced the child, as on
// macOS (observed on macOS 26.7.3, x86_64):
// - the PID version the parent reads for the child right after posix_spawn()
//   (proc_pidinfo PROC_PIDUNIQIDENTIFIERINFO) is the one the new program has
//   in its own audit token;
// - an EVFILT_PROC watch with NOTE_EXEC added right after posix_spawn() sees
//   no exec, only the exit.
// Control: a child made with fork() that calls execve() after the watch is
// added reports NOTE_EXEC, so the watch itself works. Repeat after an
// oversized execve returns E2BIG. A private Mach receive right must survive
// that failure and disappear when the same child successfully retries.
//
// The same program runs on macOS. Prints PASS and exits 0 on success.
#include <errno.h>
#include <fcntl.h>
#include <libproc.h>
#ifdef TEST_INSTALLED_GROUPS
// The separate reader uses POSIX getgroups. Without the Darwin extension
// both checks would observe the same list and miss directory membership.
#if !defined(_DARWIN_C_SOURCE) && !defined(_DARWIN_UNLIMITED_GETGROUPS)
#error The exec control must use Darwin getgroups alongside the POSIX reader
#endif
#include <limits.h>
#include "installed-groups.h"
#endif
#include <mach/mach.h>
#include <poll.h>
#include <pthread.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/event.h>
#include <sys/proc_info.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

extern char** environ;
static int failures;

// PROC_PIDUNIQIDENTIFIERINFO is not in the public SDK; layout from XNU's open-source sys/proc_info.h
#define TEST_PIDUNIQIDENTIFIERINFO 17
struct test_uniqidentifierinfo {
	uint8_t p_uuid[16];
	uint64_t p_uniqueid;
	uint64_t p_puniqueid;
	int32_t p_idversion;
	uint32_t p_reserve2;
	uint64_t p_reserve3;
	uint64_t p_reserve4;
};

static int own_audit_token(audit_token_t* token)
{
	mach_msg_type_number_t count = TASK_AUDIT_TOKEN_COUNT;
	return task_info(mach_task_self(), TASK_AUDIT_TOKEN, (task_info_t)token, &count) == KERN_SUCCESS &&
		count == TASK_AUDIT_TOKEN_COUNT;
}

static int own_version(void)
{
	audit_token_t token;
	if (!own_audit_token(&token))
		return -1;
	// val[7] holds the PID version (audit_token_to_pidversion() in libbsm)
	return (int)token.val[7];
}

static int version_of(pid_t pid)
{
	struct test_uniqidentifierinfo info;
	if (proc_pidinfo(pid, TEST_PIDUNIQIDENTIFIERINFO, 0, &info, sizeof(info)) != sizeof(info))
		return -1;
	return info.p_idversion;
}

// The events seen for pid until it exits (NOTE_EXEC and NOTE_EXIT bits).
static unsigned watch_until_exit(int kq)
{
	unsigned seen = 0;
	struct timespec timeout = { 10, 0 };
	struct kevent ev;
	while (!(seen & NOTE_EXIT))
	{
		int n = kevent(kq, NULL, 0, &ev, 1, &timeout);
		if (n <= 0)
		{
			printf("FAIL: no exit event within 10 s\n");
			failures++;
			break;
		}
		seen |= ev.fflags & (NOTE_EXEC | NOTE_EXIT);
	}
	return seen;
}

static int add_watch(pid_t pid)
{
	int kq = kqueue();
	struct kevent ev;
	EV_SET(&ev, pid, EVFILT_PROC, EV_ADD | EV_ENABLE, NOTE_EXEC | NOTE_EXIT, 0, NULL);
	if (kq < 0 || kevent(kq, &ev, 1, NULL, 0, NULL) != 0)
	{
		perror("kevent");
		failures++;
		return -1;
	}
	return kq;
}

static void test_posix_spawn(const char* self)
{
	int fds[2];
	if (pipe(fds) != 0)
	{
		perror("pipe");
		failures++;
		return;
	}
	char fd_arg[16];
	snprintf(fd_arg, sizeof(fd_arg), "%d", fds[1]);
	char* args[] = { (char*)self, "child", fd_arg, NULL };

	pid_t pid;
	int err = posix_spawn(&pid, self, NULL, NULL, args, environ);
	if (err != 0)
	{
		printf("FAIL: posix_spawn: %s\n", strerror(err));
		failures++;
		return;
	}
	int parent_view = version_of(pid);
	int kq = add_watch(pid);
	close(fds[1]);

	int child_view = -1;
	if (read(fds[0], &child_view, sizeof(child_view)) != sizeof(child_view))
		child_view = -1;
	close(fds[0]);

	unsigned seen = kq >= 0 ? watch_until_exit(kq) : 0;
	int status;
	waitpid(pid, &status, 0);

	if (parent_view != child_view || child_view == -1)
	{
		printf("FAIL: the parent read PID version %d right after posix_spawn, the new program has %d\n", parent_view, child_view);
		failures++;
	}
	if (seen & NOTE_EXEC)
	{
		printf("FAIL: a watch added after posix_spawn returned saw NOTE_EXEC\n");
		failures++;
	}
	if (!(seen & NOTE_EXIT))
	{
		printf("FAIL: no NOTE_EXIT for the spawned child\n");
		failures++;
	}
}

// The audit token does not contain saved IDs. Check the independent
// process view against the caller before comparing those fields.
static int own_ids(pid_t pid, struct proc_bsdshortinfo* ids)
{
	return proc_pidinfo(pid, PROC_PIDT_SHORTBSDINFO, 0, ids, sizeof(*ids)) == sizeof(*ids) &&
		ids->pbsi_pid == (uint32_t)pid && ids->pbsi_ruid == getuid() && ids->pbsi_uid == geteuid() &&
		ids->pbsi_rgid == getgid() && ids->pbsi_gid == getegid();
}

// A failed execve must leave the caller and its close-on-exec descriptors
// intact. Retry the same executable under the original process watch.
static int returning_exec(const char* self, int fd)
{
	long limit = sysconf(_SC_ARG_MAX);
	if (limit <= 0 || limit > 8 * 1024 * 1024 || fcntl(fd, F_SETFD, FD_CLOEXEC) < 0)
		return 1;
	char* payload = malloc((size_t)limit + 2);
	if (!payload)
		return 2;
	memset(payload, 'x', (size_t)limit + 1);
	payload[limit + 1] = 0;
	char* args[] = { (char*)self, "oversized", payload, NULL };
	pid_t pid = getpid();
	// The audit token includes the real and effective IDs and PID version.
	// Supplementary groups and the set-id flag are separate Darwin state.
	audit_token_t before, after;
	// macOS may return more than NGROUPS_MAX groups. Query the actual
	// count first, as callers such as sudo do.
	int count = getgroups(0, NULL);
	int tainted = issetugid();
	gid_t* groups = count > 0 ? calloc((size_t)count, sizeof(*groups)) : NULL;
	gid_t* current = count > 0 ? calloc((size_t)count, sizeof(*current)) : NULL;
	int status = 6;
	struct proc_bsdshortinfo original, resumed;
#ifdef TEST_INSTALLED_GROUPS
	// Darwin getgroups may query directory membership. Also compare the
	// actual process access list using the separately built POSIX reader.
	gid_t installed[NGROUPS_MAX], retained[NGROUPS_MAX];
	int n = darling_installed_groups(NGROUPS_MAX, installed);
	if (n < 0 || n > NGROUPS_MAX)
		goto out;
#endif
	if (count < 0 || (count && (!groups || !current)) || getgroups(count, groups) != count ||
		!own_ids(pid, &original) || !own_audit_token(&before) || (int)before.val[7] < 0)
		goto out;
	int result = execve(self, args, environ);
	int error = errno;
	if (result != -1 || error != E2BIG)
		status = 3;
	else if (getpid() != pid || !own_audit_token(&after) || memcmp(before.val, after.val, sizeof(before.val)) ||
		issetugid() != tainted || getgroups(0, NULL) != count || getgroups(count, current) != count ||
		(count && memcmp(groups, current, (size_t)count * sizeof(*groups))))
		status = 4;
	else if (!own_ids(pid, &resumed) ||
		original.pbsi_ruid != resumed.pbsi_ruid || original.pbsi_uid != resumed.pbsi_uid ||
		original.pbsi_rgid != resumed.pbsi_rgid || original.pbsi_gid != resumed.pbsi_gid ||
		original.pbsi_svuid != resumed.pbsi_svuid || original.pbsi_svgid != resumed.pbsi_svgid)
		status = 4;
#ifdef TEST_INSTALLED_GROUPS
	else if (darling_installed_groups(NGROUPS_MAX, retained) != n ||
		memcmp(installed, retained, (size_t)n * sizeof(*installed)))
		status = 4;
#endif
	else if (fcntl(fd, F_GETFD) != FD_CLOEXEC)
		status = 5;
	else
		status = 0;
out:
	free(current);
	free(groups);
	free(payload);
	return status;
}

// Transfer a send right to a private child receive port. The registered
// port only transports the message across fork and is cleared before exec.
static void publish_child_port(void)
{
	mach_port_array_t ports;
	mach_msg_type_number_t count;
	mach_port_t reply;
	if (mach_ports_lookup(mach_task_self(), &ports, &count) || !count || !MACH_PORT_VALID(ports[0]) ||
		mach_ports_register(mach_task_self(), NULL, 0) ||
		mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &reply))
		_exit(20);
	mach_msg_header_t message = {
		.msgh_bits = MACH_MSGH_BITS(MACH_MSG_TYPE_COPY_SEND, MACH_MSG_TYPE_MAKE_SEND),
		.msgh_size = sizeof(message), .msgh_remote_port = ports[0], .msgh_local_port = reply,
	};
	if (mach_msg(&message, MACH_SEND_MSG | MACH_SEND_TIMEOUT, sizeof(message), 0,
		MACH_PORT_NULL, 5000, MACH_PORT_NULL))
		_exit(21);
}

// The child is stopped at a socket handshake on both sides of the retry.
// Its exit cannot account for the receive right becoming a dead name.
static int check_port_and_retry(int fd, mach_port_t inbox)
{
	struct { mach_msg_header_t header; mach_msg_max_trailer_t trailer; } msg = {0};
	if (mach_msg(&msg.header, MACH_RCV_MSG | MACH_RCV_TIMEOUT, 0, sizeof(msg), inbox, 5000, MACH_PORT_NULL))
		return 0;
	mach_port_t port = msg.header.msgh_remote_port;
	mach_port_type_t type;
	struct pollfd ready = { fd, POLLIN, 0 };
	char c;
	int ok = mach_port_type(mach_task_self(), port, &type) == KERN_SUCCESS && (type & MACH_PORT_TYPE_SEND) &&
		write(fd, "r", 1) == 1 && poll(&ready, 1, 10000) == 1 && read(fd, &c, 1) == 1 && c == 's' &&
		mach_port_type(mach_task_self(), port, &type) == KERN_SUCCESS && (type & MACH_PORT_TYPE_DEAD_NAME) &&
		write(fd, "a", 1) == 1;
	mach_port_deallocate(mach_task_self(), port);
	return ok;
}

static void test_fork_exec_control(const char* self, int retry)
{
	int go[2];
	if (socketpair(AF_UNIX, SOCK_STREAM, 0, go) != 0)
	{
		perror("socketpair");
		failures++;
		return;
	}
	mach_port_t inbox = MACH_PORT_NULL;
	if (retry && (mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &inbox) ||
		mach_port_insert_right(mach_task_self(), inbox, inbox, MACH_MSG_TYPE_MAKE_SEND) ||
		mach_ports_register(mach_task_self(), &inbox, 1)))
	{
		printf("FAIL: register exec port inbox\n");
		if (MACH_PORT_VALID(inbox)) mach_port_destroy(mach_task_self(), inbox);
		close(go[0]);
		close(go[1]);
		failures++;
		return;
	}
	pid_t pid = fork();
	if (pid != 0 && retry && mach_ports_register(mach_task_self(), NULL, 0))
		failures++;
	if (pid < 0)
	{
		perror("fork");
		if (retry) mach_port_destroy(mach_task_self(), inbox);
		close(go[0]);
		close(go[1]);
		failures++;
		return;
	}
	if (pid == 0)
	{
		char c;
		close(go[1]);
		if (read(go[0], &c, 1) != 1)
			_exit(1);
		if (retry)
		{
			publish_child_port();
			int error = returning_exec(self, go[0]);
			if (error)
				_exit(10 + error);
			// Keep the previous image alive until the parent inspects its watch.
			int version = own_version();
			if (write(go[0], &version, sizeof(version)) != sizeof(version) ||
				read(go[0], &c, 1) != 1 || c != 'r')
				_exit(17);
			// The original socket remains close-on-exec. Only its duplicate
			// carries the replacement handshake.
			int sync = dup(go[0]);
			if (sync < 0)
				_exit(18);
			char arg[16];
			snprintf(arg, sizeof(arg), "%d", sync);
			char* args[] = { (char*)self, "replacement", arg, NULL };
			execve(self, args, environ);
			_exit(127);
		}
		char* args[] = { (char*)self, "child", "-1", NULL };
		execve(self, args, environ);
		_exit(127);
	}
	close(go[0]);
	int kq = add_watch(pid);
	if (write(go[1], "x", 1) != 1)
		failures++;
	else if (retry)
	{
		struct timespec now = { 0, 0 };
		struct kevent event;
		struct pollfd ready = { go[1], POLLIN, 0 };
		int version;
		if (poll(&ready, 1, 10000) != 1 ||
			recv(go[1], &version, sizeof(version), MSG_DONTWAIT) != sizeof(version) ||
			version < 0 || version_of(pid) != version)
		{
			printf("FAIL: missing or inconsistent child PID version after E2BIG\n");
			failures++;
		}
		else
		{
			if (kq < 0 || kevent(kq, NULL, 0, &event, 1, &now) != 0)
			{
				printf("FAIL: expected a quiet process watch before retry\n");
				failures++;
			}
			if (!check_port_and_retry(go[1], inbox))
			{
				printf("FAIL: child port lifetime across failed exec and retry\n");
				failures++;
			}
		}
	}
	close(go[1]);
	if (retry) mach_port_destroy(mach_task_self(), inbox);

	unsigned seen = kq >= 0 ? watch_until_exit(kq) : 0;
	if (kq >= 0)
		close(kq);
	int status = -1;
	pid_t waited = waitpid(pid, &status, 0);
	if (waited != pid || !WIFEXITED(status) || WEXITSTATUS(status) != 0)
	{
		printf("FAIL: fork exec control (retry=%d) status=%d\n", retry, status);
		failures++;
	}
	if (!(seen & NOTE_EXEC))
	{
		printf("FAIL: control: a watch added before execve() saw no NOTE_EXEC\n");
		failures++;
	}
}

struct worker_exec {
	const char* self;
	int fd;
	int result;
};

static void* worker_return(void* arg)
{
	struct worker_exec* attempt = arg;
	attempt->result = returning_exec(attempt->self, attempt->fd);
	return NULL;
}

// A returning exec can originate on a thread that exits before the process
// retries. Run this last so the fork controls above stay single-threaded.
static int retry_after_worker(const char* self)
{
	int version = own_version();
	int fds[2];
	if (version < 0 || pipe(fds))
		return 1;
	struct worker_exec attempt = { self, fds[0], -1 };
	pthread_t worker;
	if (pthread_create(&worker, NULL, worker_return, &attempt) || pthread_join(worker, NULL))
		return 1;
	if (attempt.result || own_version() != version || fcntl(fds[0], F_GETFD) != FD_CLOEXEC)
	{
		printf("FAIL: worker exec return (status=%d)\n", attempt.result);
		return 1;
	}
	close(fds[0]);
	close(fds[1]);
	char pid[16], previous[16];
	snprintf(pid, sizeof(pid), "%d", getpid());
	snprintf(previous, sizeof(previous), "%d", version);
	char* args[] = { (char*)self, "worker-retry", pid, previous, NULL };
	execve(self, args, environ);
	perror("worker retry");
	return 1;
}

int main(int argc, char** argv)
{
	if (argc == 4 && strcmp(argv[1], "worker-retry") == 0)
	{
		int version = own_version();
		if (getpid() != atoi(argv[2]) || version < 0 || version == atoi(argv[3]))
			return 1;
		printf("PASS\n");
		return 0;
	}
	if (argc == 3 && strcmp(argv[1], "replacement") == 0)
	{
		char c;
		int fd = atoi(argv[2]);
		return write(fd, "s", 1) != 1 || read(fd, &c, 1) != 1 || c != 'a';
	}
	if (argc > 1 && strcmp(argv[1], "oversized") == 0)
		return 16; // The oversized exec unexpectedly succeeded.
	if (argc > 2 && strcmp(argv[1], "child") == 0)
	{
		int fd = atoi(argv[2]);
		int v = own_version();
		if (fd >= 0)
		{
			if (write(fd, &v, sizeof(v)) != sizeof(v))
				return 1;
			close(fd);
		}
		usleep(300000);
		return 0;
	}

	for (int i = 0; i < 5; i++)
		test_posix_spawn(argv[0]);
	test_fork_exec_control(argv[0], 0);
	test_fork_exec_control(argv[0], 1);

	if (failures)
	{
		printf("FAIL (%d)\n", failures);
		return 1;
	}
	return retry_after_worker(argv[0]);
}
