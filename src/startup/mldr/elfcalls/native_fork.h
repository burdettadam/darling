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

#ifndef _MLDR_NATIVE_FORK_H_
#define _MLDR_NATIVE_FORK_H_

// Forks the process through the host libc, so that the host allocator and
// the atfork handlers of host libraries see the fork. Returns the child's PID
// in the parent, 0 in the child, or a negative Linux errno.
int __mldr_native_fork(void);

// Opt-in native fork. Only the successful parent receives a channel; every
// other return leaves it at -1. Publication failure exits the child with 127
// before guest check-in. This observes the child after libc callbacks,
// not a kernel birth event or permission to inherit protected guest state.
int __mldr_native_fork_with_child_handle(int* parent_channel);
// Optional resource handoff. The caller supplies distinct, already validated
// child endpoints and transfers ownership on valid invocation. Parent copies
// close after fork; child copies remain available for check-in.
int __mldr_native_fork_with_child_resources(int* parent_channel, int initial_child_fd,
		int replacement_child_fd);

// Consume and close the channel. Return a caller-owned CLOEXEC pidfd, or a
// negative Linux errno. Only the native thread that issued fork may consume
// its child receipt; a foreign-thread attempt leaves the channel available.
// The parent must consume every successful channel once.
int __mldr_native_fork_child_pidfd(int parent_channel);
// Cancel an unused channel on the issuing native thread without waiting for
// a child that may still be held at its initial stop.
int __mldr_native_fork_cancel_child_handle(int parent_channel);

// Provided by the loader: called around the fork to keep its own state
// consistent in both processes.
void __mldr_socket_bitmap_prefork(void);
void __mldr_socket_bitmap_postfork_parent(void);
void __mldr_socket_bitmap_postfork_child(void);
void __mldr_thread_postfork_child(void);

#endif // _MLDR_NATIVE_FORK_H_
