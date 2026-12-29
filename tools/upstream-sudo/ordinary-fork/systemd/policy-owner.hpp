// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable ordinary VM only. This checker owns the fixed test unit.
// Its P/F replies are private to the fixture, never installed CLI results.
#pragma once
#include "owner-request.hpp"
#include <darlingserver/supervisor-event.hpp>
#include <systemd/sd-daemon.h>
#include <sys/prctl.h>

namespace Trial {
inline int policyClient() {
    if (getuid() != 1000 || getgid() != 1000) return 1;
    Endpoint::NativeConnection peer;
    if (Endpoint::connectStart(peer)) return 1;
    return exchange(peer.control, peer.peer, [] { return false; });
}

class PolicyRequester final : public Requester {
    std::optional<ExternalSupervisor::LaunchAuthority> owner;
    int result = 1;
public:
    bool begin(sd_event* loop) {
        if (prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1) return false;
        std::unique_ptr<const SupervisorSelection> selected;
        if (loadSupervisorInstallation(selected) || !selected->selection.matchesLauncher(1000, 1000))
            return false;
        FD listener;
        if (Endpoint::listenNative(1000, listener)) return false;
        owner.emplace(std::move(listener), std::move(selected));
        std::optional<ExternalSupervisor> session;
        SupervisorEvent::ListenerWatch enrollment(*owner, session);
        SupervisorEvent::StartWatch start(*owner);
        if (enrollment.attach(loop) < 0 || start.attach(loop, 1000) < 0 ||
            sd_notify(1, "READY=1") <= 0) return false;
        const auto handoff = enrollment.run(Clock::now() + 30s, &start);
        if (handoff.outcome != SupervisorEvent::ListenerWatch::Outcome::Prepared ||
            handoff.status || session || *owner || owner->observePrepared(request)) return false;
        return watch.follow(loop, request, 1000, 1000, 185s, disconnect, static_cast<Requester*>(this)) >= 0;
    }

    Clock::time_point dispatchDeadline() const {
        return request.retainedAt() + SupervisorPolicy::window;
    }
    bool dispatchable() {
        return Requester::dispatchable() && !owner->retireIfStopped() && Clock::now() < dispatchDeadline();
    }
    bool notify(char value) {
        if (value != complete && !dispatchable()) return false;
        if (!Requester::notify(value)) return false;
        if (value == pending) return !owner->withdrawPrepared();
        result = value == complete ? 0 : 3;
        return true;
    }
    // PID 1 owns the independent client. The outer check requires both
    // service results and independently verifies the running guest.
    int reap() const {
        pollfd process{request.process(), POLLIN, 0};
        if (poll(&process, 1, 4000) != 1 || !(process.revents & POLLIN)) return 1;
        return result == 1 && lost ? 2 : result;
    }
};
}
