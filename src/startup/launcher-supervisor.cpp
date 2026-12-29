// SPDX-License-Identifier: GPL-3.0-or-later
#include <darlingserver/supervisor-endpoint.hpp>
#include <darlingserver/supervisor-request-lifetime.hpp>
#include <poll.h>

using namespace DarlingServer;

extern "C" void launcherRequestStart(uid_t uid, gid_t gid) {
	uid_t real, effective, saved;
	gid_t group, effectiveGroup, savedGroup;
	if (!uid || !gid || getresuid(&real, &effective, &saved) ||
		getresgid(&group, &effectiveGroup, &savedGroup) ||
		real != uid || effective != uid || saved != uid ||
		group != gid || effectiveGroup != gid || savedGroup != gid) return;

	SupervisorEndpoint::NativeConnection peer;
	if (SupervisorEndpoint::connectStart(peer)) return;
	const char marker = SupervisorTransport::RequestLifetime::startMarker;
	if (send(peer.control.fd(), &marker, sizeof(marker), MSG_NOSIGNAL) != sizeof(marker)) return;
	// Remain the live requester through the service's three-second policy
	// window. No packet or disconnect grants permission to start or join.
	pollfd pending{peer.control.fd(), POLLIN | POLLRDHUP, 0};
	(void)poll(&pending, 1, 4000);
}
