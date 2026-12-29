// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable ordinary@ service only. No requests, enrollment or guest rights.
#include <darlingserver/supervisor-worker.hpp>
using namespace DarlingServer;
using SupervisorWorker::exited;

namespace {
bool siblingRejected(pid_t child, FD& lifetime) {
    int pin;
    const auto sibling = NativeChild::create(NativeChild::PidNamespace::Inherit, pin);
    if (sibling < 0) return false;
    if (!sibling) _exit(NativeChild::verifyDirect(child, lifetime) == -ECHILD ? 0 : 1);
    FD other(pin);
    return exited(sibling, other.fd());
}

enum class Action { Cancel, Status, Guest, Shutdown };

bool launch(int executable, Action action) {
    const bool cancel = action == Action::Cancel;
    NativeChild::Gate gate;
    FD lifetime;
    const auto child = gate.create(lifetime);
    if (child < 0) return false;
    if (!child) {
        gate.awaitRelease();
        char name[] = "darling", status[] = "status", json[] = "--json", shutdown[] = "shutdown";
        char run[] = "exec", shell[] = "/usr/libexec/darling/bin/sh";
        char check[] = "/Volumes/SystemRoot/trial/owner-guest.sh";
        char* inspect[] = {name, status, json, nullptr};
        char* guest[] = {name, run, shell, check, nullptr};
        char* stop[] = {name, shutdown, nullptr};
        char home[] = "HOME=/var/lib/ordinary-worker", nonroot[] = "DARLING_NONROOT=1";
        char prefix[] = "DPREFIX=/var/lib/ordinary-worker/prefix", path[] = "PATH=/usr/bin:/bin";
        char* env[] = {home, nonroot, prefix, path, nullptr};
        auto args = action == Action::Guest ? guest : action == Action::Shutdown ? stop : inspect;
        execveat(executable, "", args, env, AT_EMPTY_PATH);
        _exit(126);
    }
    int error = NativeChild::verifyDirect(child, lifetime);
    if (!error && !siblingRejected(child, lifetime)) error = -EPROTO;
    if (!error) error = gate.release([&] {
        if (int result = NativeChild::verifyDirect(child, lifetime)) return result;
        return cancel ? -ECANCELED : 0;
    });
    if (!error && !cancel) return exited(child, lifetime.fd());
    gate.close();
    NativeChild::killAndReap(child, lifetime.fd());
    return cancel && error == -ECANCELED &&
        NativeChild::verifyDirect(child, lifetime) == -ECHILD;
}
}

int main(int argc, char** argv) {
    const bool foreground = argc == 2 && !strcmp(argv[1], "foreground");
    if (!foreground && argc != 1 && (argc != 2 || strcmp(argv[1], "guest"))) return 1;
    if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000 ||
        prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1) return 1;
    if (foreground) {
        char name[] = "darling", mode[] = "--foreground", separator[] = "--", shell[] = "/bin/sh";
        char check[] = "/Volumes/SystemRoot/trial/owner-guest.sh";
        char* arguments[] = {name, mode, separator, shell, check, nullptr};
        return SupervisorWorker::run(arguments, siblingRejected);
    }
    FD executable(open("/usr/bin/darling", O_PATH | O_NOFOLLOW | O_CLOEXEC));
    if (executable.fd() < 0) return 2;
    if (!launch(executable.fd(), Action::Cancel)) return 2;
    if (!launch(executable.fd(), Action::Status)) return 3;
    if (argc == 1) return 0;
    if (!launch(executable.fd(), Action::Guest)) return 4;
    return launch(executable.fd(), Action::Shutdown) ? 0 : 5;
}
