// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable affirmative-policy VM only. No protected enrollment.
#include <darlingserver/supervisor-service.hpp>
#include "session-result.h"

extern "C" session_result launcherRequestStart(uid_t, gid_t);
using namespace DarlingServer;

int main(int argc, char** argv) {
	if (argc == 2 && !strcmp(argv[1], "client")) {
		if (getuid() != 1000 || getgid() != 1000) return 1;
		const auto result = launcherRequestStart(getuid(), getgid());
		return result.outcome == SESSION_ORDINARY_READY && session_cli_status(result) == 1 ? 0 : 2;
	}
	if (argc != 1 && (argc != 2 || strcmp(argv[1], "retry"))) return 1;
	std::optional<SupervisorService::Authority> owner;
	gid_t group;
	if (SupervisorService::openInstallation(owner, group) || group != 1000) return 3;
	sd_event* event = nullptr;
	if (sd_event_new(&event) < 0) return 4;
	std::unique_ptr<sd_event, decltype(&sd_event_unref)> loop(event, sd_event_unref);
	SupervisorService::Intake intake(*owner);
	if (intake.attach(event, group)) return 5;
	const bool retry = argc == 2 && !strcmp(argv[1], "retry");
	for (int i = retry ? 0 : 1; i <= 1; ++i) {
		const auto result = intake.next(SupervisorService::Clock::now() + std::chrono::seconds(60));
		if (result.outcome != SupervisorEvent::ListenerWatch::Outcome::Prepared ||
				result.status || *owner || owner->retireIfStopped()) return 6;
		if (intake.probe(event, *owner) != (i == 1) || owner->hasInputs()) return 7;
	}
	// Hold the sender pin until the client has consumed the result.
	return sd_event_loop(event);
}
