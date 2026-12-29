// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable VM only. The outer check owns this one fixed, non-privileged
// service exclusively. No guest-supplied unit, command, identity or arguments.
#include <systemd/sd-bus.h>
#include <systemd/sd-event.h>
#include "owner-request.hpp"
#include <sys/stat.h>
#include <unistd.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static const char manager[] = "org.freedesktop.systemd1.Manager";
static const char root[] = "/org/freedesktop/systemd1";
static const char unit[] = "ordinary@owner.service";

struct job {
    sd_bus *bus;
    sd_event *event;
    char *path;
    int done;
};

static int removed(sd_bus_message *message, void *data, sd_bus_error *error) {
    (void)error;
    auto *job = static_cast<struct job *>(data);
    const char *path, *name, *result;
    uint32_t id;
    if (sd_bus_message_read(message, "uoss", &id, &path, &name, &result) > 0 &&
        job->path && !strcmp(job->path, path) && !strcmp(name, unit))
        job->done = !strcmp(result, "done") ? 1 : -1;
    return 0;
}

static int submit(struct job *job, const char *method, const char *mode) {
    sd_bus_message *reply = NULL;
    const char *path;
    free(job->path);
    job->path = NULL;
    job->done = 0;
    int rc = sd_bus_call_method(job->bus, NULL, root, manager, method,
        NULL, &reply, "ss", unit, mode);
    if (rc >= 0 && sd_bus_message_read(reply, "o", &path) > 0)
        job->path = strdup(path);
    sd_bus_message_unref(reply);
    return job->path != NULL;
}

static int await(struct job *job, const bool *cancel, unsigned seconds) {
    // sd_event_now can still reflect the preceding dispatch, before the
    // synchronous manager call. Each job gets its own bounded wait.
    const auto deadline = Trial::Clock::now() + std::chrono::seconds(seconds);
    while (!job->done && (!cancel || !*cancel)) {
        const auto left = std::chrono::duration_cast<std::chrono::microseconds>(
            deadline - Trial::Clock::now()).count();
        if (left <= 0 || sd_event_run(job->event, left) <= 0) return 0;
    }
    return job->done == 1 && (!cancel || !*cancel);
}

static int state(sd_bus *bus, const char *object, const char *expected) {
    char *value = NULL;
    int rc = sd_bus_get_property_string(bus, NULL, object,
        "org.freedesktop.systemd1.Unit", "ActiveState", NULL, &value);
    int ok = rc >= 0 && !strcmp(value, expected);
    free(value);
    return ok;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "request")) return Trial::client();
    if (argc != 1) return 1;
    Trial::Requester client;
    struct job job{};
    sd_bus_message *loaded = NULL, *queued = NULL;
    const char *object, *pending_path;
    uint32_t pending;
    struct stat st;
    int status = 1;
    if (fstat(STDIN_FILENO, &st) || !S_ISFIFO(st.st_mode) || Trial::cancelled() ||
        sd_event_new(&job.event) < 0 || !client.begin(job.event) || sd_bus_new(&job.bus) < 0 ||
        sd_bus_set_address(job.bus, "unix:path=/run/systemd/private") < 0 ||
        sd_bus_set_method_call_timeout(job.bus, 3000000) < 0 ||
        sd_bus_start(job.bus) < 0 || sd_bus_attach_event(job.bus, job.event, 0) < 0 ||
        sd_bus_match_signal(job.bus, NULL, NULL, root, manager, "JobRemoved", removed, &job) < 0 ||
        sd_bus_call_method(job.bus, NULL, root, manager, "Subscribe", NULL, NULL, "") < 0 ||
        sd_bus_call_method(job.bus, NULL, root, manager, "LoadUnit", NULL, &loaded, "s", unit) < 0 ||
        sd_bus_message_read(loaded, "o", &object) <= 0 ||
        sd_bus_get_property(job.bus, NULL, object, "org.freedesktop.systemd1.Unit",
            "Job", NULL, &queued, "(uo)") < 0 ||
        sd_bus_message_read(queued, "(uo)", &pending, &pending_path) <= 0) goto out;
    if (pending || state(job.bus, object, "active")) {
        if (client.notify(Trial::busy) && client.reap() == 3) status = 3;
        goto out;
    }
    if (!state(job.bus, object, "inactive") || !client.dispatchable()) goto out;

    // A lost StartUnit reply does not prove PID 1 rejected the request.
    // Only this disposable fixture has exclusive authority over the unit.
    if (submit(&job, "StartUnit", "fail") && client.notify(Trial::pending) &&
        await(&job, &client.lost, 180) &&
        state(job.bus, object, "active") && client.notify(Trial::complete) && client.reap() == 0) {
        status = 0;
    } else {
        client.detach();
        if (submit(&job, "StopUnit", "replace") && await(&job, NULL, 45) &&
            state(job.bus, object, "inactive") && client.reap() == 2) status = 2;
    }
out:
    client.detach();
    sd_bus_message_unref(queued);
    sd_bus_message_unref(loaded);
    sd_bus_flush_close_unref(job.bus);
    sd_event_unref(job.event);
    free(job.path);
    return status;
}
