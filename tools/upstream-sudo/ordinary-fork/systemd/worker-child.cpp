// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable ordinary@ service only. No requests, enrollment or guest rights.
#include <darlingserver/native-child-gate.hpp>
#include <darlingserver/startup-readiness.hpp>
#include <systemd/sd-daemon.h>
#include <sys/prctl.h>
#include <sys/un.h>
#include <cstddef>
using namespace DarlingServer;

namespace {
bool exited(pid_t child, int pin) {
    siginfo_t status{};
    int result;
    do { result = waitid(P_PIDFD, pin, &status, WEXITED); } while (result < 0 && errno == EINTR);
    return !result && status.si_pid == child && status.si_code == CLD_EXITED && !status.si_status;
}

bool siblingRejected(pid_t child, FD& lifetime) {
    int pin;
    const auto sibling = NativeChild::create(NativeChild::PidNamespace::Inherit, pin);
    if (sibling < 0) return false;
    if (!sibling) _exit(NativeChild::verifyDirect(child, lifetime) == -ECHILD ? 0 : 1);
    FD other(pin);
    return exited(sibling, other.fd());
}

// The manager accepts readiness only from its main process. Give the
// foreground CLI its own Linux autobound address, never the manager's.
struct Readiness {
    FD socket;
    char address[sizeof("NOTIFY_SOCKET=@") + sizeof(sockaddr_un::sun_path)] = "NOTIFY_SOCKET=@";

    bool open() {
        socket = FD(::socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0));
        sockaddr_un local{};
        local.sun_family = AF_UNIX;
        constexpr size_t offset = offsetof(sockaddr_un, sun_path);
        socklen_t size = sizeof(local);
        if (socket.fd() < 0 || enableStartupCredentials(socket.fd()) ||
            bind(socket.fd(), reinterpret_cast<sockaddr*>(&local), offset) ||
            getsockname(socket.fd(), reinterpret_cast<sockaddr*>(&local), &size) ||
            size <= offset + 1 || size > sizeof(local) || local.sun_path[0]) return false;
        memcpy(address + sizeof("NOTIFY_SOCKET=@") - 1, local.sun_path + 1, size - offset - 1);
        return true;
    }

    bool publish(pid_t child, FD& lifetime, int executable) {
        pollfd wait[] = {{socket.fd(), POLLIN, 0}, {lifetime.fd(), POLLIN, 0}};
        int count;
        do { count = poll(wait, 2, 150000); } while (count < 0 && errno == EINTR);
        if (count != 1 || wait[0].revents != POLLIN ||
            receiveStartupMessage(socket.fd(), {child, getuid(), getgid()}, "READY=1") ||
            NativeChild::verifyOrdinaryImage(child, lifetime, executable, getuid(), getgid())) return false;
        socket = {};
        return sd_notify(1, "READY=1") > 0;
    }
};

enum class Action { Cancel, Status, Guest, Shutdown, Foreground };

bool launch(int executable, Action action) {
    const bool cancel = action == Action::Cancel;
    const bool foreground = action == Action::Foreground;
    Readiness readiness;
    if (foreground && !readiness.open()) return false;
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
        char stay[] = "--foreground", separator[] = "--", interpreter[] = "/bin/sh";
        char* owner[] = {name, stay, separator, interpreter, check, nullptr};
        char* stop[] = {name, shutdown, nullptr};
        char home[] = "HOME=/var/lib/ordinary-worker", nonroot[] = "DARLING_NONROOT=1";
        char prefix[] = "DPREFIX=/var/lib/ordinary-worker/prefix", path[] = "PATH=/usr/bin:/bin";
        char* env[] = {home, nonroot, prefix, path, foreground ? readiness.address : nullptr, nullptr};
        auto args = foreground ? owner : action == Action::Guest ? guest : action == Action::Shutdown ? stop : inspect;
        execveat(executable, "", args, env, AT_EMPTY_PATH);
        _exit(126);
    }
    int error = NativeChild::verifyDirect(child, lifetime);
    if (!error && !siblingRejected(child, lifetime)) error = -EPROTO;
    if (!error) error = gate.release([&] {
        if (int result = NativeChild::verifyDirect(child, lifetime)) return result;
        return cancel ? -ECANCELED : 0;
    });
    if (!error && foreground && !readiness.publish(child, lifetime, executable)) error = -EPROTO;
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
    FD executable(open("/usr/bin/darling", O_PATH | O_NOFOLLOW | O_CLOEXEC));
    if (executable.fd() < 0) return 2;
    if (foreground) return launch(executable.fd(), Action::Foreground) ? 0 : 6;
    if (!launch(executable.fd(), Action::Cancel)) return 2;
    if (!launch(executable.fd(), Action::Status)) return 3;
    if (argc == 1) return 0;
    if (!launch(executable.fd(), Action::Guest)) return 4;
    return launch(executable.fd(), Action::Shutdown) ? 0 : 5;
}
