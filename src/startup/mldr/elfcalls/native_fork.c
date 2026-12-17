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

#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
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
	pid_t child;
	pid_t issuer;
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

static int receive_child(int socket, pid_t expected)
{
	struct pollfd source = { .fd = socket, .events = POLLIN };
	char byte;
	struct iovec iov = { &byte, sizeof(byte) };
	union { struct cmsghdr align; char data[CMSG_SPACE(sizeof(int)) + CMSG_SPACE(sizeof(struct ucred))]; } control;
	struct msghdr msg = { .msg_iov = &iov, .msg_iovlen = 1,
		.msg_control = control.data, .msg_controllen = sizeof(control.data) };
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
	if (received == 0)
		return -EPIPE;
	int fd = -1;
	pid_t sender = -1;
	int rights = 0, credentials_seen = 0, malformed = 0;
	for (struct cmsghdr* header = CMSG_FIRSTHDR(&msg); header; header = CMSG_NXTHDR(&msg, header)) {
		if (header->cmsg_level != SOL_SOCKET || header->cmsg_len < CMSG_LEN(0)) {
			malformed = 1; continue;
		}
		if (header->cmsg_type == SCM_RIGHTS) {
			size_t bytes = header->cmsg_len - CMSG_LEN(0);
			if (!bytes || bytes % sizeof(int)) malformed = 1;
			for (size_t index = 0; index + sizeof(int) <= bytes; index += sizeof(int)) {
				int received_fd;
				memcpy(&received_fd, (char*)CMSG_DATA(header) + index, sizeof(received_fd));
				if (++rights == 1) fd = received_fd;
				else close(received_fd);
			}
		} else if (header->cmsg_type == SCM_CREDENTIALS &&
				header->cmsg_len == CMSG_LEN(sizeof(struct ucred))) {
			struct ucred credentials;
			memcpy(&credentials, CMSG_DATA(header), sizeof(credentials));
			credentials_seen++;
			sender = credentials.pid;
		} else malformed = 1;
	}
	if (received != 1 || byte != 'P' || rights != 1 || credentials_seen != 1 ||
			malformed || sender != expected ||
			(msg.msg_flags & (MSG_TRUNC | MSG_CTRUNC))) {
		close(fd);
		return -EPROTO;
	}
	return fd;
}

#ifdef MLDR_NATIVE_FORK_TEST
int __mldr_test_receive_child(int socket, pid_t expected) { return receive_child(socket, expected); }
#endif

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
	if (selected->issuer != (pid_t)syscall(SYS_gettid)) {
		__mldr_socket_bitmap_postfork_parent();
		return -EPERM;
	}
	selected->receiving = 1;
	__mldr_socket_bitmap_postfork_parent();

	int fd = receive_child(parent_channel, selected->child);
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

int __mldr_native_fork_cancel_child_handle(int parent_channel)
{
	__mldr_socket_bitmap_prefork();
	struct fork_channel** slot = &channels;
	while (*slot && (*slot)->reader != parent_channel)
		slot = &(*slot)->next;
	if (!*slot || (*slot)->receiving) {
		__mldr_socket_bitmap_postfork_parent();
		return -EBADF;
	}
	if ((*slot)->issuer != (pid_t)syscall(SYS_gettid)) {
		__mldr_socket_bitmap_postfork_parent();
		return -EPERM;
	}
	struct fork_channel* selected = *slot;
	*slot = selected->next;
	close(selected->reader);
	__mldr_socket_bitmap_postfork_parent();
	free(selected);
	return 0;
}

static int native_fork(int* parent_channel, int initial_child_fd, int replacement_child_fd)
{
	struct fork_channel* channel = NULL;
	int pair[2];
	if (parent_channel) {
		*parent_channel = -1;
		channel = calloc(1, sizeof(*channel));
		if (!channel) {
			if (initial_child_fd >= 0) close(initial_child_fd);
			if (replacement_child_fd >= 0) close(replacement_child_fd);
			return -ENOMEM;
		}
	}
	__mldr_socket_bitmap_prefork();
	if (channel && socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair) < 0) {
		int error = errno;
		__mldr_socket_bitmap_postfork_parent();
		free(channel);
		if (initial_child_fd >= 0) close(initial_child_fd);
		if (replacement_child_fd >= 0) close(replacement_child_fd);
		return -error;
	}
	if (channel) {
		int enabled = 1;
		if (setsockopt(pair[0], SOL_SOCKET, SO_PASSCRED, &enabled, sizeof(enabled)) < 0) {
			int error = errno;
			close(pair[0]); close(pair[1]);
			__mldr_socket_bitmap_postfork_parent();
			free(channel);
			if (initial_child_fd >= 0) close(initial_child_fd);
			if (replacement_child_fd >= 0) close(replacement_child_fd);
			return -error;
		}
	}
	// Keep the exact native issuer through libc's atfork callbacks. A later
	// thread cannot consume its returned child handle as its own observation.
	pid_t issuer = (pid_t)syscall(SYS_gettid);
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
		if (initial_child_fd >= 0) close(initial_child_fd);
		if (replacement_child_fd >= 0) close(replacement_child_fd);
		if (channel) {
			close(pair[1]);
			if (result < 0) {
				close(pair[0]);
				free(channel);
			} else {
				channel->reader = pair[0];
				channel->child = result;
				channel->issuer = issuer;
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
	return native_fork(NULL, -1, -1);
}

int __mldr_native_fork_with_child_handle(int* parent_channel)
{
	return parent_channel ? native_fork(parent_channel, -1, -1) : -EINVAL;
}

int __mldr_native_fork_with_child_resources(int* parent_channel, int initial_child_fd,
		int replacement_child_fd)
{
	if (!parent_channel || initial_child_fd < 0 || replacement_child_fd < 0 ||
		initial_child_fd == replacement_child_fd)
		return -EINVAL;
	return native_fork(parent_channel, initial_child_fd, replacement_child_fd);
}
