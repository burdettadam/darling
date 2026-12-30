// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable affirmative-policy VM only. No protected enrollment.
#include <darlingserver/guest-runtime.hpp>
#include "initial_image.h"
#include "session-result.h"

extern "C" session_result launcherRequestStart(uid_t, gid_t);
using namespace DarlingServer;

// Disposable service only. Exercise direct ownership without executing
// anything in the child, assigning credentials or reporting guest readiness.
class DirectTrial final : public SupervisorService::RuntimeIntake {
public:
	int run() {
		sigset_t blocked;
		sigemptyset(&blocked);
		// An unrelated inherited block must survive both launches.
		sigaddset(&blocked, SIGUSR1);
		if (sigprocmask(SIG_BLOCK, &blocked, nullptr)) return 10;
		sigset_t original;
		if (sigprocmask(SIG_BLOCK, nullptr, &original)) return 10;
		gid_t group;
		if (start(group) || group != 1000) return 11;
		for (int exitCode : {0, 41, 42}) {
			if (prepare(SupervisorService::Clock::now() + std::chrono::seconds(60))) return 12;
			DirectCaller caller(*this);
			if (!caller || DirectCaller(*this)) return 13;
			SupervisorService::Authority::CallerDelivery delivery;
			if (!exitCode) {
				// Reject only after the real image validator has succeeded.
				static bool verified = false;
				auto refuse = [](int fd) {
					verified = mldr_initial_image_validate(fd) == 0;
					return verified ? -EBADMSG : -EPROTO;
				};
				const pid_t denied = caller.create(refuse, delivery);
				if (!denied) _exit(44);
				if (!verified || denied != -EBADMSG || delivery || delivery.profile || owner->hasInputs()) return 18;
				if (waitpid(-1, nullptr, WNOHANG) != -1 || errno != ECHILD) return 19;
				continue;
			}
			const pid_t pid = caller.create(mldr_initial_image_validate, delivery);
			if (!pid) {
				const auto& profile = delivery.profile;
				if (!profile || profile->uid != 1000 || profile->gid != 1000 ||
						profile->groups.size() != 2 || profile->groups[0] != 1000 || profile->groups[1] != 4243 ||
						profile->procRoot.fd() < 3 || profile->userNamespace.fd() < 3)
					_exit(43);
				sigset_t inherited;
				if (sigprocmask(SIG_BLOCK, nullptr, &inherited)) _exit(45);
				for (int signal : {SIGTERM, SIGINT, SIGCHLD, SIGUSR1})
					if (sigismember(&inherited, signal) != sigismember(&original, signal)) _exit(46);
				// Stay live past both the policy window and the CLI's first
				// reply timeout. Only the pending handoff keeps both peers.
				if (exitCode == 41 && sleep(5)) _exit(47);
				_exit(exitCode);
			}
			if (pid < 0 || delivery) return 14;
			sigset_t parent;
			if (sigprocmask(SIG_BLOCK, nullptr, &parent) || sigismember(&parent, SIGCHLD) != 1) return 20;
			siginfo_t status{};
			if (caller.wait(status) || status.si_pid != pid || status.si_code != CLD_EXITED ||
					status.si_status != exitCode) return 15;
			if (waitpid(pid, nullptr, WNOHANG) != -1 || errno != ECHILD) return 16;
			if (owner->hasInputs() || caller.wait(status) != -ENODATA) return 17;
		}
		return 0;
	}
};

int main(int argc, char** argv) {
	if (argc == 2 && !strcmp(argv[1], "direct")) return DirectTrial().run();
	if (argc == 2 && !strcmp(argv[1], "withdrawn")) {
		if (getuid() != 1000 || getgid() != 1000) return 1;
		const auto result = launcherRequestStart(getuid(), getgid());
		return result.outcome == SESSION_TRANSPORT_LOST && session_cli_status(result) == 1 ? 0 : 2;
	}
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
