// SPDX-License-Identifier: GPL-3.0-or-later
#include <darlingserver/supervisor-endpoint.hpp>
#include <darlingserver/native-child-gate.hpp>
#include <darlingserver/supervisor-request-lifetime.hpp>
#include <darlingserver/supervisor-transport.hpp>
#include "session-result.h"

using namespace DarlingServer;

// Supervised starts keep the creation handle for the entire readiness
// wait. A failed pin must never fall back to reopening the numeric PID.
extern "C" pid_t launcherCloneServer(int* handle) {
	NativeChild::Gate gate;
	FD lifetime;
	const pid_t child = gate.create(lifetime);
	if (!child) {
		gate.awaitRelease();
		return 0;
	}
	int error = child < 0 ? child : gate.release([&] {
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

extern "C" session_result launcherRequestStart(uid_t uid, gid_t gid) {
	const session_result unsent{SESSION_NOT_DISPATCHED, 0};
	uid_t real, effective, saved;
	gid_t group, effectiveGroup, savedGroup;
	if (!uid || !gid || getresuid(&real, &effective, &saved) ||
		getresgid(&group, &effectiveGroup, &savedGroup) ||
		real != uid || effective != uid || saved != uid ||
		group != gid || effectiveGroup != gid || savedGroup != gid) return unsent;

	SupervisorEndpoint::NativeConnection peer;
	if (SupervisorEndpoint::connectStart(peer)) return unsent;
	using Request = SupervisorTransport::RequestLifetime;
	const char marker = Request::startMarker;
	// The supervisor may close immediately after its final packet. Validate
	// the sender, exact frame and absence of rights before reporting denial.
	// No reply grants permission to start a server or join a prefix.
	const auto start = NativeWorkContext::Clock::now();
	const auto budget = NativeWorkContext{}.withDeadline(start + std::chrono::seconds(4));
	SupervisorTransport::Reply reply;
	bool started = false;
	char answer = 0;
	const auto status = SupervisorTransport::exchange(budget, peer.control.fd(), peer.peer,
		&marker, sizeof(marker), &answer, sizeof(answer), 0, -1, reply, started);
	if (!started) return unsent;
	if (status.succeeded()) {
		if (answer == Request::startDenied) return {SESSION_DENIED, 0};
		if (answer == Request::startChallenge) return {SESSION_AUTHENTICATION_REQUIRED, 0};
		if (answer == Request::workerPending) {
			// Continue on the original pinned connection. Never resend the
			// start marker or accept rights from an ordinary worker probe.
			const auto finish = NativeWorkContext{}.withDeadline(start + Request::workerBudget);
			std::array<FD, 1> none;
			if (SupervisorTransport::waitCapture(finish, peer.control.fd(), -1,
					reply.peer.fd(), POLLIN).succeeded() &&
					!receiveSupervisorPacketN(peer.control.fd(), peer.peer, &answer, 1, 0, none) &&
					answer == Request::workerReady && !SupervisorTransport::supervisorStatus(reply.peer.fd()) &&
					finish.checkpoint().succeeded()) return {SESSION_ORDINARY_READY, 0};
		}
	}
	return {SESSION_TRANSPORT_LOST, 0};
}
