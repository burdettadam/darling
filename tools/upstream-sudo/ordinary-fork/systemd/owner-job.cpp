// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable VM only. The outer check owns this one fixed, non-privileged
// service exclusively. No guest-supplied unit, command, identity or arguments.
#include <systemd/sd-bus.h>
#include <systemd/sd-event.h>
#include "owner-request.hpp"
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
    Trial::Requester client;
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

    Message property(const char* object, const char* name, const char* type) {
        auto reply = call(object, "org.freedesktop.DBus.Properties", "Get", "ss",
            "org.freedesktop.systemd1.Unit", name);
        if (reply && sd_bus_message_enter_container(reply.get(), 'v', type) <= 0) reply.reset();
        return reply;
    }

    bool state(const char* object, const char* value) {
        auto reply = property(object, "ActiveState", "s");
        const char* actual;
        return reply && sd_bus_message_read(reply.get(), "s", &actual) > 0 && !strcmp(actual, value);
    }

    bool runJob() {
        for (auto& entry : early) entry = {};
        done = 0;
        collecting = true;
        auto reply = call(root, manager, stopping ? "StopUnit" : "StartUnit",
            "ss", unit, stopping ? "replace" : "fail");
        bool ok = reply && sd_bus_message_read(reply.get(), "o", &expected) > 0;
        if (ok && !stopping) {
            ok = client.notify(Trial::pending);
            deadline = Clock::now() + 180s;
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
        struct stat st;
        if (fstat(STDIN_FILENO, &st) || !S_ISFIFO(st.st_mode) || Trial::cancelled() ||
            sd_event_new(&event) < 0 || !client.begin(event) || sd_bus_new(&bus) < 0 ||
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

        if (runJob() && state(object, "active") && client.notify(Trial::complete) &&
            client.reap() == 0) return 0;

        // A lost StartUnit reply does not prove PID 1 rejected the request.
        // Only this disposable fixture has exclusive authority over the unit.
        client.detach();
        stopping = true;
        deadline = Clock::now() + 45s;
        return runJob() && state(object, "inactive") && client.reap() == 2 ? 2 : 1;
    }
};
}

int main(int argc, char** argv) {
    if (argc == 2 && !strcmp(argv[1], "request")) return Trial::client();
    if (argc != 1) return 1;
    return Owner{}.run();
}
