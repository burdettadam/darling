// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable ordinary@ service only. No requests, enrollment or guest rights.
#include <darlingserver/native-child-gate.hpp>
#include <sys/prctl.h>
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

bool launch(int executable, bool cancel) {
    NativeChild::Gate gate;
    FD lifetime;
    const auto child = gate.create(lifetime);
    if (child < 0) return false;
    if (!child) {
        gate.awaitRelease();
        const char* args[] = {"darling", "status", "--json", nullptr};
        char* env[] = {nullptr};
        execveat(executable, "", const_cast<char* const*>(args), env, AT_EMPTY_PATH);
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

int main() {
    if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000 ||
        prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1) return 1;
    FD executable(open("/usr/bin/darling", O_PATH | O_NOFOLLOW | O_CLOEXEC));
    if (executable.fd() < 0 || !launch(executable.fd(), true)) return 2;
    return launch(executable.fd(), false) ? 0 : 3;
}
