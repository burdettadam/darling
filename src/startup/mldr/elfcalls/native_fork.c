/*
This file is part of Darling.

Copyright (C) 2026 Darling Developers

Darling is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

Darling is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with Darling.  If not, see <http://www.gnu.org/licenses/>.
*/

#include <errno.h>
#include <poll.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include "native_fork.h"

// The socket bitmap lock already serializes loader forks. Keep outstanding
// readers visible to the child cleanup path, including during a blocking
// receive. No lock is held while waiting for another process.
struct fork_channel {
	int reader;
	int receiving;
	struct fork_channel* next;
};
static struct fork_channel* channels;

union child_control {
	struct cmsghdr align;
	char data[CMSG_SPACE(sizeof(int))];
};

static int publish_child(int socket)
{
#ifdef SYS_pidfd_open
	// Obtain the child's own lifetime, never a later lookup by the parent.
	int fd = syscall(SYS_pidfd_open, getpid(), 0);
	if (fd < 0)
		return 0;
	char byte = 'P';
	struct iovec iov = { &byte, sizeof(byte) };
	union child_control control = {0};
	struct msghdr msg = { .msg_iov = &iov, .msg_iovlen = 1,
		.msg_control = control.data, .msg_controllen = sizeof(control.data) };
	struct cmsghdr* header = CMSG_FIRSTHDR(&msg);
	header->cmsg_level = SOL_SOCKET;
	header->cmsg_type = SCM_RIGHTS;
	header->cmsg_len = CMSG_LEN(sizeof(fd));
	memcpy(CMSG_DATA(header), &fd, sizeof(fd));
	// The caller always closes the sender. Failure gives the parent EOF.
	ssize_t sent;
	do {
		sent = sendmsg(socket, &msg, MSG_NOSIGNAL | MSG_DONTWAIT);
	} while (sent < 0 && errno == EINTR);
	close(fd);
	return sent == 1;
#else
	(void)socket;
	return 0;
#endif
}

static int receive_child(int socket)
{
	struct pollfd source = { .fd = socket, .events = POLLIN };
	char byte;
	struct iovec iov = { &byte, sizeof(byte) };
	union child_control control;
	struct msghdr msg = { .msg_iov = &iov, .msg_iovlen = 1,
		.msg_control = control.data, .msg_controllen = CMSG_LEN(sizeof(int)) };
	// A signal (including an unrelated SIGCHLD) must not cancel another
	// fork or renew the timeout. Never wait with the bitmap locked.
	struct timespec start, now;
	if (clock_gettime(CLOCK_MONOTONIC, &start) < 0)
		return -errno;
	ssize_t received;
	do {
		if (clock_gettime(CLOCK_MONOTONIC, &now) < 0)
			return -errno;
		long elapsed = (now.tv_sec - start.tv_sec) * 1000 + (now.tv_nsec - start.tv_nsec) / 1000000;
		if (elapsed >= 30000)
			return -ETIMEDOUT;
		int ready = poll(&source, 1, 30000 - elapsed);
		if (!ready)
			return -ETIMEDOUT;
		received = ready < 0 ? -1 : recvmsg(socket, &msg, MSG_DONTWAIT | MSG_CMSG_CLOEXEC);
	} while (received < 0 && errno == EINTR);
	if (received < 0)
		return -errno;
	struct cmsghdr* header = CMSG_FIRSTHDR(&msg);
	if (!header || header->cmsg_level != SOL_SOCKET || header->cmsg_type != SCM_RIGHTS ||
			header->cmsg_len != CMSG_LEN(sizeof(int)))
		return received == 0 ? -EPIPE : -EPROTO;
	int fd;
	memcpy(&fd, CMSG_DATA(header), sizeof(fd));
	if (received != 1 || byte != 'P' || (msg.msg_flags & (MSG_TRUNC | MSG_CTRUNC))) {
		close(fd);
		return -EPROTO;
	}
	return fd;
}

int __mldr_native_fork_child_pidfd(int parent_channel)
{
	__mldr_socket_bitmap_prefork();
	struct fork_channel* selected = channels;
	while (selected && selected->reader != parent_channel)
		selected = selected->next;
	if (!selected || selected->receiving) {
		__mldr_socket_bitmap_postfork_parent();
		return -EBADF;
	}
	selected->receiving = 1;
	__mldr_socket_bitmap_postfork_parent();

	int fd = receive_child(parent_channel);
	__mldr_socket_bitmap_prefork();
	struct fork_channel** slot = &channels;
	while (*slot != selected)
		slot = &(*slot)->next;
	*slot = selected->next;
	close(parent_channel);
	__mldr_socket_bitmap_postfork_parent();
	free(selected);
	return fd;
}

static int native_fork(int* parent_channel)
{
	struct fork_channel* channel = NULL;
	int pair[2];
	if (parent_channel) {
		*parent_channel = -1;
		channel = calloc(1, sizeof(*channel));
		if (!channel)
			return -ENOMEM;
	}
	__mldr_socket_bitmap_prefork();
	if (channel && socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair) < 0) {
		int error = errno;
		__mldr_socket_bitmap_postfork_parent();
		free(channel);
		return -error;
	}
	int result = fork();
	int saved_errno = errno;
	if (result == 0) {
		if (channel) {
			close(pair[0]);
			int published = publish_child(pair[1]);
			close(pair[1]);
			// No registration can complete if the parent lacks the handle.
			// Exit before guest check-in, leaving the parent its actual PID.
			if (!published)
				_exit(127);
			free(channel);
		}
		while (channels) {
			struct fork_channel* inherited = channels;
			channels = inherited->next;
			close(inherited->reader);
			free(inherited);
		}
		// Yama's ptracer exception (see mldr.c) is not inherited across fork,
		// and darlingserver needs it to read and write the child's memory
		// from the child's first RPC on (with ptrace_scope 1, process_vm_*
		// fails with EPERM otherwise). posix_spawn's child goes straight to
		// execve, so this cannot wait until later.
		prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0);
		__mldr_thread_postfork_child();
		__mldr_socket_bitmap_postfork_child();
	} else {
		if (channel) {
			close(pair[1]);
			if (result < 0) {
				close(pair[0]);
				free(channel);
			} else {
				channel->reader = pair[0];
				channel->next = channels;
				channels = channel;
				*parent_channel = pair[0];
			}
		}
		__mldr_socket_bitmap_postfork_parent();
	}
	/* Preserve fork's errno even if lock cleanup changes it. */
	return result < 0 ? -saved_errno : result;
}

int __mldr_native_fork(void)
{
	return native_fork(NULL);
}

int __mldr_native_fork_with_child_handle(int* parent_channel)
{
	return parent_channel ? native_fork(parent_channel) : -EINVAL;
}
