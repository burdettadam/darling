// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <darlingserver/exec-transition.h>
#include <errno.h>
#include <signal.h>
#include <darlingserver/native-standard-descriptors.h>
#include <sys/syscall.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

// A successful native exec unshares the file table. Keep the single-threaded
// loader interval free of signal handlers from before check-in through the
// completion reply. This local guard is never a server admission receipt.
struct mldr_exec_guard {
	dserver_exec_transition_t transition;
	uint64_t previous;
	bool active;
	bool protectedStartup;
	bool pinned;
	int sources[3], flags[3];
};

// Restrict new unprivileged native inspection through guest entry. This
// cannot retire pre-existing observers or authenticate a loader to Server.
static inline int mldr_exec_protect(void) {
	if (prctl(PR_SET_DUMPABLE, 0UL, 0UL, 0UL, 0UL) < 0) return -errno;
	return prctl(PR_GET_DUMPABLE, 0UL, 0UL, 0UL, 0UL) == 0 ? 0 : -EPERM;
}

// Protection must precede the RPC that receives private SCM_RIGHTS.
static inline int mldr_exec_checked_in(struct mldr_exec_guard* guard, int result) {
	if (result <= 0) return result;
	if (!guard->active || guard->protectedStartup || result != DSERVER_EXEC_CHECKIN_PROTECT)
		return -EPROTO;
	int error = mldr_exec_protect();
	if (!error) guard->protectedStartup = true;
	return error;
}

struct mldr_install_context {
	const int* original;
	bool restricted;
};

static inline int mldr_private_stream(int original, int issued) {
	int alias = dserver_native_standard_verify_alias(original, issued);
	if (alias != -ESTALE) return alias ? alias : -EPERM;
	struct stat before, after;
	if (fstat(original, &before) || fstat(issued, &after)) return -errno;
	if (before.st_dev != after.st_dev || before.st_ino != after.st_ino ||
		before.st_mode != after.st_mode || before.st_rdev != after.st_rdev) return -ESTALE;
	int flags = fcntl(original, F_GETFL);
	if (flags < 0) return -errno;
	int next = fcntl(issued, F_GETFL);
	if (next < 0) return -errno;
	// pipe2 omits the Linux O_LARGEFILE bit added by reopening pipefs.
	if (S_ISFIFO(before.st_mode))
		return next == flags || next == (flags | 0100000) ? 0 : -ESTALE;
	if (!S_ISCHR(before.st_mode) || major(before.st_rdev) != 1 || minor(before.st_rdev) != 3 ||
		(flags & O_ACCMODE) != O_RDWR || next != flags) return -EPERM;
	return 0;
}

static inline int mldr_exec_mask(int operation, const uint64_t* mask, uint64_t* previous) {
	long result;
	do { result = syscall(SYS_rt_sigprocmask, operation, mask, previous, sizeof(*mask)); }
	while (result < 0 && errno == EINTR);
	return result < 0 ? -errno : 0;
}

static inline bool mldr_exec_guard_matches(const struct mldr_exec_guard* guard,
	const dserver_exec_transition_t* transition) {
	return guard->active && guard->transition.process_identity == transition->process_identity &&
		guard->transition.attempt == transition->attempt;
}

static inline int mldr_exec_guard_begin(struct mldr_exec_guard* guard,
	const dserver_exec_transition_t* transition) {
	if (guard->active || !transition->process_identity || !transition->attempt) return -EINVAL;
	const uint64_t blocked = UINT64_MAX;
	int error = mldr_exec_mask(SIG_BLOCK, &blocked, &guard->previous);
	if (error) return error;
	guard->transition = *transition;
	guard->active = true;
	return 0;
}

// Hold the loader's confirmed aliases through the reply. The original
// flags are copied separately because an alias shares its status flags.
static inline int mldr_exec_guard_pin(struct mldr_exec_guard* guard) {
	if (!guard->active || guard->pinned) return -EINVAL;
	int pins[3] = {-1, -1, -1};
	for (int slot = 0; slot < 3; ++slot) {
		pins[slot] = fcntl(slot, F_DUPFD_CLOEXEC, 3);
		if (pins[slot] < 0 || (guard->flags[slot] = fcntl(pins[slot], F_GETFL)) < 0) {
			int error = -errno;
			dserver_native_standard_discard_owned(pins);
			return error;
		}
	}
	for (int i = 0; i < 3; ++i) guard->sources[i] = pins[i];
	guard->pinned = true;
	return 0;
}

static inline int mldr_exec_guard_verify(const struct mldr_exec_guard* guard) {
	if (guard->protectedStartup != guard->pinned) return -EPROTO;
	if (!guard->pinned) return 0;
	if (prctl(PR_GET_DUMPABLE, 0UL, 0UL, 0UL, 0UL) != 0) return -EPERM;
	for (int slot = 0; slot < 3; ++slot) {
		if (fcntl(slot, F_GETFD) != 0 || fcntl(slot, F_GETFL) != guard->flags[slot]) return -ESTALE;
		int error = dserver_native_standard_verify_alias(slot, guard->sources[slot]);
		if (error) return error;
	}
	return 0;
}

static inline int mldr_exec_guard_complete(struct mldr_exec_guard* guard,
	const dserver_exec_transition_t* transition) {
	if (!mldr_exec_guard_matches(guard, transition)) return -ESTALE;
	guard->active = false;
	int result = mldr_exec_guard_verify(guard);
	if (!result) result = dserver_rpc_exec_complete(transition->process_identity, transition->attempt);
	if (!result) result = mldr_exec_guard_verify(guard);
	if (guard->pinned) {
		dserver_native_standard_discard_owned(guard->sources);
		guard->pinned = false;
	}
	// A failed loader exits. Never run a pending handler on its failure path.
	if (result) return result < 0 ? result : -EPROTO;
	return mldr_exec_mask(SIG_SETMASK, &guard->previous, NULL);
}
