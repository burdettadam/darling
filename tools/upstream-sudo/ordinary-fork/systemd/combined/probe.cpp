// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable affirmative-policy VM only. No protected enrollment.
#include <darlingserver/guest-runtime.hpp>
#include "session-result.h"

extern "C" session_result launcherRequestStart(uid_t, gid_t);
using namespace DarlingServer;

int main(int argc, char** argv) {
	if (argc == 2 && !strcmp(argv[1], "client")) {
		if (getuid() != 1000 || getgid() != 1000) return 1;
		const auto result = launcherRequestStart(getuid(), getgid());
		return result.outcome == SESSION_ORDINARY_READY && session_cli_status(result) == 1 ? 0 : 2;
	}
	const bool groups = argc == 2 && !strcmp(argv[1], "groups");
	if (!groups && argc != 1 && (argc != 2 || strcmp(argv[1], "retry"))) return 1;
	using Runtime = SupervisorService::GuestRuntime;
	Runtime runtime(Runtime::Mode::OrdinaryProbe);
	gid_t group;
	if (runtime.start(group) || group != 1000) return 2;
	if (groups) {
		const auto refused = runtime.next(SupervisorService::Clock::now() + std::chrono::seconds(60));
		if (refused.outcome != Runtime::Outcome::Withdrawn || refused.status != -ESTALE) return 6;
	}
	const bool retry = groups || (argc == 2 && !strcmp(argv[1], "retry"));
	for (int i = retry ? 0 : 1; i <= 1; ++i) {
		const auto result = runtime.next(SupervisorService::Clock::now() + std::chrono::seconds(60));
		const auto expected = i ? Runtime::Outcome::OrdinaryReady : Runtime::Outcome::Unconfirmed;
		if (result.status || result.outcome != expected) return 7;
	}
	// Hold the sender pin until the client has consumed the result.
	return runtime.serve() == 0 ? 0 : 1;
}
