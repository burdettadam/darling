// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable VM only. The outer check owns this one fixed, non-privileged
// service exclusively. No guest-supplied unit, command, identity or arguments.
#include <systemd/sd-bus.h>
#include <systemd/sd-event.h>
#include <systemd/sd-login.h>
#include <cstdlib>
#include "owner-request.hpp"
#ifdef DARLING_TEST_POLICY_OWNER
#include "policy-owner.hpp"
#endif
#include <sys/syscall.h>
#include <memory>
#include <cstring>

namespace {
using namespace std::chrono_literals;
using Clock = Trial::Clock;
using Message = std::unique_ptr<sd_bus_message, decltype(&sd_bus_message_unref)>;
constexpr char manager[] = "org.freedesktop.systemd1.Manager";
constexpr char root[] = "/org/freedesktop/systemd1";
constexpr char unit[] = "ordinary@owner.service";

struct Owner {
#ifdef DARLING_TEST_POLICY_OWNER
    Trial::PolicyRequester client;
#else
    Trial::Requester client;
#endif
    sd_event* event = nullptr;
    sd_bus* bus = nullptr;
    bool stopping = false;
    Clock::time_point deadline{};

    // StopUnit(replace) may retire both the old start and the new stop
    // before the method reply identifies which job we requested.
    struct Completion {
        Message message{nullptr, sd_bus_message_unref};
        const char* path = nullptr;
        bool success = false;
    };
    Completion early[2];
    const char* expected = nullptr;
    bool collecting = false;
    int done = 0;

    ~Owner() {
        client.detach();
        sd_bus_close_unref(bus);
        sd_event_unref(event);
    }

    static int removed(sd_bus_message* message, void* data, sd_bus_error*) {
        auto& owner = *static_cast<Owner*>(data);
        const char *path, *name, *result;
        uint32_t id;
        if (!owner.collecting || owner.done ||
            sd_bus_message_read(message, "uoss", &id, &path, &name, &result) <= 0 ||
            strcmp(name, unit)) return 0;
        const bool ok = !strcmp(result, "done");
        if (owner.expected) {
            if (!strcmp(owner.expected, path)) owner.done = ok ? 1 : -1;
        } else {
            for (auto& entry : owner.early) {
                if (entry.message) continue;
                entry.message.reset(sd_bus_message_ref(message));
                entry.path = path;
                entry.success = ok;
                return 0;
            }
            owner.done = -1;
        }
        return 0;
    }

    // Callbacks only collect messages. The outer checker drives the same
    // event loop as the request watch, including during method submission.
    template<class Ready>
    bool wait(Ready ready) {
        while (stopping || !client.lost) {
            const auto left = std::chrono::duration_cast<std::chrono::microseconds>(
                deadline - Clock::now()).count();
            if (left <= 0) return false;
            if (ready()) return true;
            if (sd_event_run(event, left) <= 0) return false;
        }
        return false;
    }

    template<class... Args>
    Message call(const char* object, const char* interface, const char* method,
                 const char* types, Args... args) {
        Message reply{nullptr, sd_bus_message_unref};
        sd_bus_slot* pending = nullptr;
        auto receive = [](sd_bus_message* message, void* data, sd_bus_error*) {
            static_cast<Message*>(data)->reset(sd_bus_message_ref(message));
            return 1;
        };
        int rc = sd_bus_call_method_async(bus, &pending, nullptr, object, interface,
            method, receive, &reply, types, args...);
        bool received = rc >= 0 && wait([&] { return !!reply; });
        sd_bus_slot_unref(pending);
        if (!received || sd_bus_message_get_errno(reply.get())) reply.reset();
        return reply;
    }

    Message property(const char* object, const char* name, const char* type,
                     const char* interface = "org.freedesktop.systemd1.Unit") {
        auto reply = call(object, "org.freedesktop.DBus.Properties", "Get", "ss",
            interface, name);
        if (reply && sd_bus_message_enter_container(reply.get(), 'v', type) <= 0) reply.reset();
        return reply;
    }

    bool state(const char* object, const char* value, const char* name = "ActiveState") {
        auto reply = property(object, name, "s");
        const char* actual;
        return reply && sd_bus_message_read(reply.get(), "s", &actual) > 0 && !strcmp(actual, value);
    }

    // Bind the ready indication to the invocation observed during that job.
    sd_id128_t invocation{};
    uint32_t pid = 0;
    DarlingServer::FD process;

    bool readInvocation(const char* object, sd_id128_t& id) {
        auto reply = property(object, "InvocationID", "ay");
        const void* bytes;
        size_t size;
        if (!reply || sd_bus_message_read_array(reply.get(), 'y', &bytes, &size) <= 0 ||
            size != sizeof(id)) return false;
        memcpy(&id, bytes, size);
        return !sd_id128_is_null(id);
    }

    bool mainPid(const char* object, uint32_t& value) {
        auto reply = property(object, "MainPID", "u", "org.freedesktop.systemd1.Service");
        return reply && sd_bus_message_read(reply.get(), "u", &value) > 0;
    }

    bool jobMatches(const char* object, const char* wanted) {
        auto job = property(object, "Job", "(uo)");
        const char* path;
        uint32_t number;
        return job && sd_bus_message_read(job.get(), "(uo)", &number, &path) > 0 &&
            (wanted ? number && !strcmp(path, wanted) : !number);
    }

    bool liveOwner() const {
        using namespace DarlingServer;
        // Check the service manager's MainPID against the unit observed
        // from the pinned task, including after a cancelled start and retry.
        char* observed = nullptr;
        if (sd_pidfd_get_unit(process.fd(), &observed) < 0) return false;
        std::unique_ptr<char, decltype(&std::free)> name(observed, std::free);
        if (!name || strcmp(name.get(), unit)) return false;
        NativePidfd::Info info{};
        int current;
        return !NativePidfd::readInfo(process.fd(), NativePidfd::pidMask | NativePidfd::credsMask, info)
            && !NativePidfd::processId(info, current, 1)
            && !NativePidfd::checkOrdinaryIds(info, pid, 1000, 1000)
            && !processLifetimeStatus(process.fd());
    }

    bool pinOwner(const char* object) {
        // MainPID is still zero during ExecStartPre. Keep processing client
        // cancellation and JobRemoved while waiting for PID 1 to spawn it.
        while (!done && !client.lost && Clock::now() < deadline) {
            if (!mainPid(object, pid)) return false;
            if (pid) {
                if (pid <= 1 || pid > INT_MAX) return false;
                process = DarlingServer::FD(static_cast<int>(syscall(SYS_pidfd_open, pid, 0)));
                // PID 1 can publish MainPID before the child finishes User=/Group=.
                // Pin its lifetime here. Require all ordinary IDs at readiness.
                int child;
                return process.fd() >= 0 && readInvocation(object, invocation) &&
                    jobMatches(object, expected) &&
                    !DarlingServer::NativePidfd::query(process.fd(), child, 1) &&
                    child == static_cast<int>(pid) && !DarlingServer::processLifetimeStatus(process.fd());
            }
            if (sd_event_run(event, 50000) < 0) return false;
        }
        return false;
    }

    bool ready(const char* object) {
        sd_id128_t current{};
        uint32_t main;
        return state(object, "active") && state(object, "running", "SubState") &&
            mainPid(object, main) && main == pid && readInvocation(object, current) &&
            sd_id128_equal(invocation, current) && jobMatches(object, nullptr) && liveOwner();
    }

    bool runJob(const char* object) {
        for (auto& entry : early) entry = {};
        done = 0;
        collecting = true;
        auto reply = call(root, manager, stopping ? "StopUnit" : "StartUnit",
            "ss", unit, stopping ? "replace" : "fail");
        bool ok = reply && sd_bus_message_read(reply.get(), "o", &expected) > 0;
        if (ok && !stopping) {
            ok = client.notify(Trial::pending);
            deadline = Clock::now() + 180s;
            if (ok) ok = pinOwner(object);
        }
        if (ok) {
            for (auto& entry : early) {
                if (entry.message && !done && !strcmp(expected, entry.path))
                    done = entry.success ? 1 : -1;
            }
            ok = wait([&] { return done != 0; }) && done == 1;
        }
        collecting = false;
        expected = nullptr;
        return ok;
    }

    int run() {
        if (sd_event_new(&event) < 0 || !client.begin(event) || sd_bus_new(&bus) < 0 ||
            sd_bus_set_address(bus, "unix:path=/run/systemd/private") < 0 ||
            sd_bus_set_method_call_timeout(bus, 3000000) < 0 || sd_bus_start(bus) < 0 ||
            sd_bus_attach_event(bus, event, 0) < 0 ||
            sd_bus_match_signal(bus, nullptr, nullptr, root, manager, "JobRemoved", removed, this) < 0)
            return 1;
        deadline = client.dispatchDeadline();
        if (!call(root, manager, "Subscribe", "")) return 1;
        auto loaded = call(root, manager, "LoadUnit", "s", unit);
        const char *object, *path;
        uint32_t pending;
        if (!loaded || sd_bus_message_read(loaded.get(), "o", &object) <= 0) return 1;
        auto queued = property(object, "Job", "(uo)");
        if (!queued || sd_bus_message_read(queued.get(), "(uo)", &pending, &path) <= 0) return 1;
        if (pending || state(object, "active"))
            return client.notify(Trial::busy) && client.reap() == 3 ? 3 : 1;
        if (!state(object, "inactive") || !client.dispatchable()) return 1;

        if (runJob(object) && ready(object) && client.notify(Trial::complete) &&
            client.reap() == 0) return 0;

        // A lost StartUnit reply does not prove PID 1 rejected the request.
        // Only this disposable fixture has exclusive authority over the unit.
        client.detach();
        stopping = true;
        deadline = Clock::now() + 45s;
        return runJob(object) && state(object, "inactive") && client.reap() == 2 ? 2 : 1;
    }
};
}

int main(int argc, char** argv) {
#ifdef DARLING_TEST_POLICY_OWNER
    if (argc == 2 && !strcmp(argv[1], "request")) return Trial::policyClient();
#else
    if (argc == 2 && !strcmp(argv[1], "request")) return Trial::client();
#endif
    if (argc != 1) return 1;
    return Owner{}.run();
}
