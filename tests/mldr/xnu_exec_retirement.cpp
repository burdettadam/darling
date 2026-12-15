// SPDX-License-Identifier: GPL-3.0-or-later
// Link the Server's actual retirement methods to the selected XNU host caller.
// The host fixture supplies the pending state, task and scheduling.
// No checkout admission, credential operations or real RPC dispatch.
#include <darlingserver/process.hpp>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <poll.h>

using namespace DarlingServer;
using Filesystem::ReadableObject;
thread_local unsigned processLockDepth, threadLockDepth, credentialLockDepth;

#include "retirement.inc"

namespace {
dtape_task_t fixtureTask{};
std::unique_ptr<Process> process;
uint64_t delayedListener;
unsigned lockedCloses;

void require(bool condition, const char* label) {
    if (!condition) {
        std::fprintf(stderr, "FAIL selected retirement: %s\n", label);
        std::exit(2);
    }
}

std::shared_ptr<ReadableObject> pin(int fd) {
    auto held = std::make_shared<ReadableObject>();
    require(ReadableObject::pin(fd, *held) == 0 && fcntl(held->descriptor(), F_GETFD) == FD_CLOEXEC,
        "independent close-on-exec reference");
    return held;
}

bool closed(int fd) {
    return fcntl(fd, F_GETFD) == -1 && errno == EBADF;
}
}

extern "C" int __real_close(int);
extern "C" int __wrap_close(int fd) {
    if (processLockDepth || threadLockDepth) ++lockedCloses;
    return __real_close(fd);
}

extern "C" void selected_pending(uint64_t identity, uint64_t attempt, int image, int environment) {
    if (!process) {
        process = std::make_unique<Process>(&fixtureTask);
        // The fixture's unused process-lifetime pipe must not enter the retry.
        process->_pidfd.reset();
        process->lifetimeWriter.reset();
        process->identity = identity;
    }
    require(identity == process->eternalID() && attempt == process->_lastExecAttempt + 1 &&
        !process->_pendingSelectedExec && process->_pendingExecAttempts.empty(), "fresh pending attempt");
    auto selected = std::make_shared<Process::PreparedExec>();
    selected->attempt = attempt;
    selected->image = pin(image);
    if (environment >= 0) {
        auto startup = std::make_shared<Process::ExecStartup>();
        startup->environment = pin(environment);
        selected->startup = std::move(startup);
    }
    process->_lastExecAttempt = attempt;
    process->_pendingExecAttempts.emplace(attempt, selected->image);
    process->_pendingSelectedExec = selected;
    if (delayedListener) {
        process->noteExecFailed(delayedListener);
        require(process->_pendingSelectedExec == selected && delayedListener < attempt &&
            process->_pendingExecAttempts.at(attempt) == selected->image &&
            !selected->blockingDomain->cancellationRequested(), "late listener disturbed retry");
        delayedListener = 0;
        std::puts("PASS delayed failure leaves the new pending attempt intact");
    }
}

extern "C" int selected_cancel(uint64_t identity, uint64_t attempt, int listener, bool listenerFirst) {
    require(process && process->_pendingSelectedExec, "cancellation without pending attempt");
    pollfd event{listener, POLLIN | POLLHUP, 0};
    require(poll(&event, 1, 0) == 1 && (event.revents & POLLIN) && (event.revents & POLLHUP),
        "caller must signal and close its writer before cancellation");
    const auto& selected = process->_pendingSelectedExec;
    std::weak_ptr<Process::PreparedExec> lifetime = selected;
    const int image = selected->image->descriptor();
    const int environment = selected->startup ? selected->startup->environment->descriptor() : -1;
    auto domain = selected->blockingDomain;
    std::weak_ptr<BlockingCancellationDomain> weakDomain = domain;
    // Exercise both scheduling orders. The C fixture separately checks the
    // precise listener byte and EOF, so leave its native pipe unread.
    if (listenerFirst) {
        process->noteExecFailed(attempt);
        require(lifetime.expired() && process->_pendingExecAttempts.empty() && closed(image) &&
            (environment < 0 || closed(environment)) && domain->cancellationRequested() && !lockedCloses,
            "listener must retire all references before explicit cancellation");
    }
    const int result = process->cancelExecCheckout(identity, attempt);
    require(!result && lifetime.expired() && process->_pendingExecAttempts.empty() &&
        process->_lastExecAttempt == attempt && process->_execImageSequence == 0 &&
        domain->cancellationReasons() == static_cast<uint32_t>(BlockingCancellationReason::AttemptRetired),
        "exact pending state and attempt cancellation");
    domain.reset();
    require(weakDomain.expired() && !lockedCloses && closed(image) && (environment < 0 || closed(environment)),
        "retired owners and descriptor release outside locks");
    if (environment < 0) {
        if (!listenerFirst) {
            process->noteExecFailed(attempt);
            require(!process->_pendingSelectedExec && process->_pendingExecAttempts.empty() && !lockedCloses,
                "late listener after refused Bind");
        }
        std::puts(listenerFirst ? "PASS listener-first cancellation is idempotent after refused Bind" :
            "PASS explicit cancellation retires the refused Bind before the listener");
        process.reset();
    } else if (listenerFirst) {
        std::puts("PASS listener retires both bound descriptors before explicit cancellation");
    } else {
        std::puts("PASS explicit cancellation retires both bound descriptors before the listener");
        delayedListener = attempt;
    }
    return result;
}

// The error-reporting child exits instead of publishing a second attempt.
extern "C" void selected_finish_failure(uint64_t attempt) {
    require(process && process->_lastExecAttempt == attempt &&
        (!delayedListener || delayedListener == attempt), "unexpected terminal attempt");
    if (delayedListener) {
        process->noteExecFailed(delayedListener);
        delayedListener = 0;
    }
    require(!process->_pendingSelectedExec && process->_pendingExecAttempts.empty() &&
        !process->_execImageSequence && !lockedCloses, "pending state after terminal exec failure");
    process.reset();
    std::puts("PASS terminal failure retires the selected attempt without a retry");
}
