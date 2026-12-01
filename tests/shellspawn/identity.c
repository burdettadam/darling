/*
 * This file is part of Darling.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

// Exercise the production spawnShell command handler over a real socketpair.
// Only identity changes and fork are wrapped: no host credentials are changed
// and no command is executed. The fork wrapper marks the launch boundary.
// Contract: arbitrary setgid needs effective UID zero, so it precedes setuid;
// either failed call must stop the launch. Public API reference:
// https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setuid.2.html
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>
#include "shellspawn.h"

void spawnShell(int fd);
void waitForSystemConfig(void) {}

static uid_t effective_uid;
static gid_t effective_gid;
static int uid_error, gid_error, forks, failures;
static char calls[8];
static unsigned call_count;

static void record(char call)
{
	if (call_count + 1 >= sizeof(calls))
		exit(2);
	calls[call_count++] = call;
	calls[call_count] = '\0';
}

int __wrap_setgid(gid_t gid)
{
	record('G');
	if (gid_error || (effective_uid != 0 && gid != effective_gid)) {
		errno = gid_error ? gid_error : EPERM;
		return -1;
	}
	effective_gid = gid;
	return 0;
}

int __wrap_setuid(uid_t uid)
{
	record('U');
	if (uid_error) {
		errno = uid_error;
		return -1;
	}
	effective_uid = uid;
	return 0;
}

pid_t __wrap_fork(void)
{
	forks++;
	errno = EAGAIN;
	return -1;
}

static void setup_failed(const char* operation)
{
	perror(operation);
	exit(2);
}

static void send_command(int fd, shellspawn_cmd_type_t command, const void* data, unsigned short size)
{
	struct shellspawn_cmd header = { command, size };
	if (write(fd, &header, sizeof(header)) != sizeof(header)
			|| (size && write(fd, data, size) != size))
		setup_failed("write command");
}

static void send_go(int fd, int null_fd)
{
	struct shellspawn_cmd header = { SHELLSPAWN_GO, 0 };
	struct iovec iov = { &header, sizeof(header) };
	union {
		struct cmsghdr alignment;
		char bytes[CMSG_SPACE(3 * sizeof(int))];
	} control = {0};
	struct msghdr message = {0};
	message.msg_iov = &iov;
	message.msg_iovlen = 1;
	message.msg_control = control.bytes;
	message.msg_controllen = sizeof(control.bytes);
	struct cmsghdr* ancillary = CMSG_FIRSTHDR(&message);
	ancillary->cmsg_level = SOL_SOCKET;
	ancillary->cmsg_type = SCM_RIGHTS;
	ancillary->cmsg_len = CMSG_LEN(3 * sizeof(int));
	int streams[3] = { null_fd, null_fd, null_fd };
	memcpy(CMSG_DATA(ancillary), streams, sizeof(streams));
	if (sendmsg(fd, &message, 0) != sizeof(header))
		setup_failed("send go");
}

static void check(const char* name, const int* ids, unsigned short size,
		int fail_gid, int fail_uid, const char* expected_calls,
		int expected_forks, uid_t expected_uid, gid_t expected_gid)
{
	int sockets[2];
	if (socketpair(AF_UNIX, SOCK_STREAM, 0, sockets) != 0)
		setup_failed("socketpair");
	int null_fd = open("/dev/null", O_RDWR);
	if (null_fd < 0)
		setup_failed("open /dev/null");
	static const char executable[] = "/bin/true";
	send_command(sockets[0], SHELLSPAWN_SETEXEC, executable, sizeof(executable));
	send_command(sockets[0], SHELLSPAWN_SETUIDGID, ids, size);
	send_go(sockets[0], null_fd);
	close(null_fd);
	if (shutdown(sockets[0], SHUT_WR) != 0)
		setup_failed("shutdown");
	effective_uid = effective_gid = 0;
	uid_error = fail_uid;
	gid_error = fail_gid;
	forks = call_count = 0;
	calls[0] = '\0';
	spawnShell(sockets[1]);
	close(sockets[0]);
	int passed = strcmp(calls, expected_calls) == 0 && forks == expected_forks
		&& effective_uid == expected_uid && effective_gid == expected_gid;
	printf("%s: %s: calls=%s forks=%d uid=%u gid=%u\n", passed ? "PASS" : "FAIL",
		name, calls, forks, (unsigned) effective_uid, (unsigned) effective_gid);
	if (!passed)
		failures++;
}

int main(void)
{
	int ids[3] = { 1001, 1002, 7 };
	check("group changes before losing root", ids, 2 * sizeof(int), 0, 0, "GU", 1, 1001, 1002);
	check("failed group change prevents UID change and launch", ids, 2 * sizeof(int), EPERM, 0, "G", 0, 0, 0);
	check("failed UID change prevents launch", ids, 2 * sizeof(int), 0, EINVAL, "GU", 0, 0, 1002);
	check("empty identity command prevents launch", ids, 0, 0, 0, "", 0, 0, 0);
	check("short identity command prevents launch", ids, sizeof(int), 0, 0, "", 0, 0, 0);
	check("oversized identity command prevents launch", ids, sizeof(ids), 0, 0, "", 0, 0, 0);
	ids[0] = ids[1] = 0;
	check("root identity follows the same checked path", ids, 2 * sizeof(int), 0, 0, "GU", 1, 0, 0);
	printf("SHELLSPAWN_IDENTITY_RESULT checks=7 failures=%d\n", failures);
	return failures ? 1 : 0;
}
