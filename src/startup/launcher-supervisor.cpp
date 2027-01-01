// SPDX-License-Identifier: GPL-3.0-or-later
#include <darlingserver/supervisor-endpoint.hpp>
#include <darlingserver/native-child-gate.hpp>
#include <darlingserver/native-inherited-fds.hpp>
#include <darlingserver/supervisor-request-lifetime.hpp>
#include <darlingserver/supervisor-transport.hpp>
#include "session-result.h"
#include <darlingserver/external-supervisor.hpp>
#include <darlingserver/supervisor-record.hpp>
#include <charconv>
#ifdef DARLING_QUALIFY_UNIT_OWNER
#include <systemd/sd-login.h>
#endif
#include <linux/close_range.h>
#include <sys/file.h>
extern "C" {
#include "launcher-prefix.h"
}

using namespace DarlingServer;

// Supervised starts keep the creation handle for the entire readiness
// wait. A failed pin must never fall back to reopening the numeric PID.
using Delivery = ExternalSupervisor::LaunchAuthority::CallerDelivery;
static pid_t cloneServer(int* handle, Delivery* delivery, int confirmation = -1) {
	NativeChild::Gate gate;
	FD lifetime;
	const pid_t child = gate.create(lifetime);
	if (!child) {
		if (delivery) delivery->server = {};
		gate.awaitRelease();
		return 0;
	}
	int error = child < 0 ? child : NativeChild::verifyDirect(child, lifetime);
	if (!error && delivery) {
		error = NativePidfd::checkDirectIdentity(lifetime.fd(), getpid(), child, getuid(), getgid());
		if (!error) error = std::move(delivery->server).send(child, lifetime.fd());
	}
#ifdef DARLING_QUALIFY_UNIT_OWNER
	// The qualification child must never leave its private creation gate.
	// Only an authenticated abort distinguishes a completed birth check
	// from a malformed packet, timeout or transport failure.
	if (!error && confirmation >= 0) {
		ucred peer{};
		std::array<FD, 1> none;
		char marker;
		pollfd pending{confirmation, POLLIN | POLLRDHUP, 0};
		const bool aborted = !readChannelPeer(confirmation, peer) && !peer.uid && !peer.gid &&
			poll(&pending, 1, 3000) == 1 && pending.revents == POLLIN &&
			!receiveSupervisorPacketN(confirmation, peer, &marker, 1, 0, none) && marker == 'A' &&
			!NativeChild::verifyDirect(child, lifetime);
		gate.close();
		NativeChild::killAndReap(child, lifetime.fd());
		return aborted ? -2 : -1;
	}
#else
	(void)confirmation;
#endif
	if (!error) error = gate.release([&] {
		return NativeChild::verifyDirect(child, lifetime);
	});
	if (error) {
		gate.close();
		if (child > 0) NativeChild::killAndReap(child, lifetime.fd());
		errno = -error;
		return -1;
	}
	*handle = lifetime.extract();
	return child;
}

extern "C" pid_t launcherCloneServer(int* handle) {
	return cloneServer(handle, nullptr);
}

static int parseHandle(const char* text) {
	int fd = -1;
	const char* end = text + strlen(text);
	auto result = std::from_chars(text, end, fd);
	return result.ec == std::errc{} && result.ptr == end && fd >= 3 ? fd : -1;
}

static int waitForServer(FD reader, pid_t pid, FD lifetime) {
	const int handle = lifetime.fd();
	int status = 0;
	const int ready = launcherWaitForOwnedServer(reader.fd(), pid, handle, 30000, &status);
	reader = {};
	if (ready < 0) {
		NativeChild::killAndReap(pid, handle);
		return 1;
	}
	if (!ready) return WIFEXITED(status) && WEXITSTATUS(status) ? WEXITSTATUS(status) : 1;
	pid_t ended;
	do { ended = waitpid(pid, &status, 0); } while (ended < 0 && errno == EINTR);
	return ended == pid && WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}

// The trusted setup worker cloned the server before dropping its own
// IDs and execing this CLI. Exec preserves parentage. Report only a
// live direct child on the private service channel, never a PID from argv.
extern "C" int launcherWaitSupervised(const char* report, const char* pin, const char* pipe, const char* gate) try {
	const int channel = parseHandle(report), handle = parseHandle(pin), input = parseHandle(pipe);
	const int release = parseHandle(gate);
	if (release < 3 || release == channel || release == handle || release == input ||
			channel < 3 || handle < 3 || input < 3 || channel == handle || channel == input || handle == input)
		return 1;
	const pid_t service = getppid();
	StartupBirthReport birth;
	FD lifetime(handle), reader(input);
	NativeChild::Gate serverGate;
	if (serverGate.inheritWriter(FD(release))) return 1;
	if (birth.recover(FD(channel), service) || launcherPrepareServerFork() ||
			prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != service) return 1;
	std::string state;
	if (!SupervisorRecord::ordinaryState(state)) return 1;
	FD directory(open(".", O_DIRECTORY | O_RDONLY | O_CLOEXEC));
	if (!directory || flock(directory.fd(), LOCK_EX | LOCK_NB)) return 1;
	struct stat info{};
	int flags = fcntl(input, F_GETFL);
	if (flags < 0 || (flags & (O_ACCMODE | O_PATH | O_NONBLOCK)) != O_RDONLY ||
			fstat(input, &info) || !S_ISFIFO(info.st_mode)) return 1;
	pid_t pid;
	if (fcntl(handle, F_SETFD, FD_CLOEXEC) || fcntl(input, F_SETFD, FD_CLOEXEC) ||
			NativePidfd::query(handle, pid, getpid()) || NativeChild::verifyDirect(pid, lifetime)) return 1;
	// The waiting CLI skips normal prefix setup. Create its two siblings
	// only after the permanent identity drop, relative to the locked state
	// directory. The server independently pins both before mounting.
	for (const char* name : {"prefix", "prefix.workdir"}) {
		if (mkdirat(directory.fd(), name, 0700) && errno != EEXIST) return 1;
		struct stat entry{};
		if (fstatat(directory.fd(), name, &entry, AT_SYMLINK_NOFOLLOW) ||
				!S_ISDIR(entry.st_mode) || entry.st_uid != getuid() || (entry.st_mode & 0022)) return 1;
	}
	if (std::move(birth).send(pid, handle)) return 1;
	if (serverGate.release([&] {
		return getppid() == service ? NativeChild::verifyDirect(pid, lifetime) : -ESTALE;
	})) return 1;
	serverGate.close();
	return waitForServer(std::move(reader), pid, std::move(lifetime));
} catch (...) { return 1; }

// A supervised foreground owner has no shell command, credential or
// filesystem selection arguments. The direct entry authenticates both
// endpoints against the live root parent. Never retry a refused launch as a local CLI invocation.
static int runSupervisedOwner(Delivery& delivery, pid_t service, pid_t parent, int confirmation = -1) {
	std::string state;
	if (!SupervisorRecord::ordinaryState(state) || launcherPrepareServerFork() ||
			prctl(PR_SET_PDEATHSIG, SIGKILL) || parent != getppid()) return 1;
	FD executable;
	struct stat info{};
	if (SupervisorRecord::pinServer(executable, info) || (info.st_mode & (S_ISUID | S_ISGID))) return 1;
	FD directory(open(".", O_DIRECTORY | O_RDONLY | O_CLOEXEC));
	if (!directory || flock(directory.fd(), LOCK_EX | LOCK_NB)) return 1;
	int pipes[2];
	if (pipe2(pipes, O_CLOEXEC)) return 1;
	FD reader(pipes[0]), writer(pipes[1]);
	if (moveAboveStdio(writer) || moveAboveStdio(executable)) return 1;
	auto uid = std::to_string(getuid()), gid = std::to_string(getgid());
	auto readiness = std::to_string(writer.fd());
	const pid_t owner = getpid();
	int handle = -1;
	pid_t pid = cloneServer(&handle, &delivery, confirmation);
#ifdef DARLING_QUALIFY_UNIT_OWNER
	if (confirmation >= 0) return pid == -2 ? 75 : 1;
#endif
	if (pid < 0) return 1;
	if (!pid) {
		if (prctl(PR_SET_PDEATHSIG, SIGKILL) || owner != getppid() ||
				syscall(SYS_close_range, 3U, ~0U, CLOSE_RANGE_CLOEXEC)) _exit(126);
		FD report;
		if (delivery.child.passToExec(service, report) || fcntl(writer.fd(), F_SETFD, 0)) _exit(126);
		auto channel = std::to_string(report.fd());
		char name[] = "darlingserver", noRepair[] = "0", path[] = "PATH=/usr/bin:/bin";
		char* arguments[]{name, state.data(), uid.data(), gid.data(), readiness.data(), noRepair, channel.data(), nullptr};
		char* environment[]{path, nullptr};
		execveat(executable.fd(), "", arguments, environment, AT_EMPTY_PATH);
		_exit(126);
	}
	executable = {};
	FD lifetime(handle);
	writer = {};
	delivery = {};
	return waitForServer(std::move(reader), pid, std::move(lifetime));
}

extern "C" int launcherSupervisedOwner(const char* first, const char* second) try {
	const int server = parseHandle(first), child = parseHandle(second);
	if (server < 0 || child < 0 || server == child) return 1;
	Delivery delivery;
	const pid_t service = getppid();
	if (delivery.recoverReports(FD(server), FD(child)) || !closeInheritedRanges(server, child)) return 1;
	return runSupervisedOwner(delivery, service, service);
} catch (...) { return 1; }

#ifdef DARLING_QUALIFY_UNIT_OWNER
// Separate qualification entry. The worker is the CLI parent, never
// the report authority. Only the installed service may confirm this pair.
extern "C" int launcherSupervisedUnit(const char* first, const char* second) try {
	const int a = parseHandle(first), b = parseHandle(second);
	if (a < 3 || b < 3 || a == b || !closeInheritedRanges(a, b)) return 1;
	const pid_t parent = getppid();
	if (parent <= 1 || prctl(PR_SET_PDEATHSIG, SIGKILL) || parent != getppid()) return 1;
	ucred service{};
	FD supervisor;
	if (readChannelPeer(a, service) || service.pid <= 1 || service.uid || service.gid ||
		SupervisorTransport::pinExpectedChannelPeer(a, service, supervisor)) return 2;
	char* name = nullptr;
	int supervisorPid;
	if (NativePidfd::query(supervisor.fd(), supervisorPid, 1) || supervisorPid != service.pid ||
		sd_pidfd_get_unit(supervisor.fd(), &name) < 0) return 2;
	std::unique_ptr<char, decltype(&free)> unit(name, free);
	if (!unit || strcmp(name, "darling-exec-supervisor.service")) return 2;
	Delivery delivery;
	if (delivery.server.recover(FD(a), service.pid) || delivery.child.recover(FD(b), service.pid) ||
		SupervisorTransport::channelPairStatus(a, b, service) ||
		SupervisorTransport::prepareChannel(a, service)) return 3;
	if (SupervisorTransport::supervisorStatus(supervisor.fd()) || sendSupervisorPacket(a, "R", 1)) return 4;
	const auto budget = NativeWorkContext{}.withDeadline(NativeWorkContext::Clock::now() + std::chrono::seconds(3));
	std::array<FD, 2> pins;
	char marker;
	if (!SupervisorTransport::waitCapture(budget, a, supervisor.fd(), -1, POLLIN, -1, b).succeeded() ||
		receiveSupervisorPacketN(a, service, &marker, 1, 2, pins) || marker != 'B') return 5;
	if (NativePidfd::checkDirectIdentity(pins[0].fd(), 1, parent, getuid(), getgid()) ||
		NativePidfd::checkDirectIdentity(pins[1].fd(), parent, getpid(), getuid(), getgid()) ||
		processLifetimeStatus(pins[0].fd()) || processLifetimeStatus(pins[1].fd()) ||
		parent != getppid() || SupervisorTransport::channelPairStatus(a, b, service)) return 6;
	FD confirmation(fcntl(a, F_DUPFD_CLOEXEC, 3));
	if (!confirmation) return 7;
	return runSupervisedOwner(delivery, service.pid, parent, confirmation.fd());
} catch (...) { return 1; }
#endif

static session_result requestStart(uid_t uid, gid_t gid, bool interactive, const char* command = nullptr) {
	const session_result unsent{SESSION_NOT_DISPATCHED, 0};
	using Request = SupervisorTransport::RequestLifetime;
	Request::SelectedCommand selected;
	if (command && (!interactive || !selected.encode(command))) return unsent;
	uid_t real, effective, saved;
	gid_t group, effectiveGroup, savedGroup;
	if (!uid || !gid || getresuid(&real, &effective, &saved) ||
		getresgid(&group, &effectiveGroup, &savedGroup) ||
		real != uid || effective != uid || saved != uid ||
		group != gid || effectiveGroup != gid || savedGroup != gid) return unsent;

	SupervisorEndpoint::NativeConnection peer;
	if (SupervisorEndpoint::connectStart(peer)) return unsent;
	const char marker = interactive ? Request::interactiveStart : Request::startMarker;
	// The supervisor may close immediately after its final packet. Validate
	// the sender, exact frame and absence of rights before reporting denial.
	// No reply grants permission to start a server or join a prefix.
	const auto start = NativeWorkContext::Clock::now();
	// Only explicit interaction permits a policy prompt. Never reconnect or
	// turn a challenge into a second request.
	const auto wait = std::chrono::seconds(4) +
		(interactive ? Request::authenticationWindow : std::chrono::seconds::zero());
	const auto budget = NativeWorkContext{}.withDeadline(start + wait);
	SupervisorTransport::Reply reply;
	bool started = false;
	char answer = 0;
	const auto status = SupervisorTransport::exchange(budget, peer.control.fd(), peer.peer,
		command ? selected.bytes.data() : &marker, command ? selected.size : sizeof(marker),
		&answer, sizeof(answer), 0, -1, reply, started);
	if (!started) return unsent;
	if (status.succeeded()) {
		if (answer == Request::startDenied) return {SESSION_DENIED, 0};
		if (answer == Request::startChallenge) return {SESSION_AUTHENTICATION_REQUIRED, 0};
		if ((!interactive && answer == Request::workerPending) || answer == Request::enrollmentPending) {
			// One pending frame, one final frame on the original connection.
			// Direct enrollment cannot publish an ordinary probe result.
			const bool worker = answer == Request::workerPending;
			const auto limit = worker ? Request::workerBudget : SupervisorTransport::timeout;
			// Interactive enrollment begins only after the affirmative policy reply.
			const auto origin = interactive ? NativeWorkContext::Clock::now() : start;
			const auto finish = NativeWorkContext{}.withDeadline(origin + limit);
			std::array<FD, 1> none;
			Request::CommandResult result{};
			if (SupervisorTransport::waitCapture(finish, peer.control.fd(), -1,
					reply.peer.fd(), POLLIN).succeeded() &&
					!receiveSupervisorPacketN(peer.control.fd(), peer.peer, result.data(),
						command ? result.size() : 1, 0, none) &&
					!SupervisorTransport::supervisorStatus(reply.peer.fd()) && finish.checkpoint().succeeded()) {
				if (command) {
					if (!worker && result[0] == Request::commandExited) return {SESSION_EXITED, result[1]};
				} else {
					if (worker && result[0] == Request::workerReady) return {SESSION_ORDINARY_READY, 0};
					if (!worker && result[0] == Request::startDenied) return {SESSION_DENIED, 0};
				}
			}
		}
	}
	return {SESSION_TRANSPORT_LOST, 0};
}

extern "C" session_result launcherRequestStart(uid_t uid, gid_t gid) {
	return requestStart(uid, gid, false);
}

extern "C" session_result launcherRequestInteractiveStart(uid_t uid, gid_t gid, const char* command) {
	return requestStart(uid, gid, true, command);
}
