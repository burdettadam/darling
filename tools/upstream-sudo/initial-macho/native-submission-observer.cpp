// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "native-submission-observer.hpp"
#include <darlingserver/blocking-work.hpp>
#include <darlingserver/call.hpp>
#include <darlingserver/exec-startup.h>
#include <darlingserver/message.hpp>
#include <darlingserver/process.hpp>
#include <darlingserver/rpc.h>
#include <darlingserver/thread.hpp>
#include "retained-image-memory-fixture.hpp"
#include <atomic>
#include <cerrno>
#include <cstring>
#include <mutex>
#include <sys/socket.h>
#include <sys/un.h>
#include <utility>

using namespace DarlingServer;
namespace {
enum Failure : uint32_t {
    InvalidArm = 1, RequestEnvelope, RequestIdentity, DuplicateRequest,
    SubmissionIdentity, Selection, DomainNotIdle, Seal, DuplicateSubmission,
    ReplyEnvelope, DuplicateReply, UnexpectedAdmission, ObserverException,
};
struct Observer {
    std::mutex mutex;
    std::atomic<bool> enabled{false};
    std::atomic<uint32_t> failure{0};
    NativeSubmissionObserver::Snapshot value;
    // Immutable after enabled's release publication.
    int nativePid = 0, namespacePid = 0, namespaceTid = 0;
    uint64_t processIdentity = 0, threadIdentity = 0;
    std::weak_ptr<Process> process;
    std::weak_ptr<Thread> thread;
    std::weak_ptr<Call> checkin;
    std::weak_ptr<const void> attempt;
    std::weak_ptr<BlockingCancellationDomain> domain;
    BlockingWorkProvenance provenance;
    uint64_t routeAttempt = 0;
    sockaddr_un replyAddress{};
    socklen_t replyAddressSize = 0;
};
Observer observer;
void fail(Failure failure) noexcept {
    uint32_t expected = 0;
    observer.failure.compare_exchange_strong(expected, failure, std::memory_order_relaxed);
}
template<class A, class B>
bool sameOwner(const A& a, const B& b) noexcept {
    return !a.owner_before(b) && !b.owner_before(a);
}
struct Request {
    bool selected = false;
    dserver_rpc_callhdr_t header{};
    uint64_t processIdentity = 0, attempt = 0;
    uint32_t phase = 0;
    ucred credentials{};
    sockaddr_un address{};
    socklen_t addressSize = 0;
};

Request readRequest(const Message& message) noexcept {
    Request request;
    try {
        if (!observer.enabled.load(std::memory_order_acquire) ||
            message.data().size() < sizeof(request.header)) return request;
        std::memcpy(&request.header, message.data().data(), sizeof(request.header));
        if (request.header.number != dserver_callnum_exec_checkin &&
            request.header.number != dserver_callnum_exec_startup &&
            request.header.number != dserver_callnum_exec_complete) return request;
        if (!message.copyCredentialsOut(request.credentials) ||
            request.credentials.pid != observer.nativePid) return request;
        request.selected = true;
        const auto& raw = message.rawHeader();
        if (!raw.msg_name || raw.msg_namelen < sizeof(sa_family_t) ||
            raw.msg_namelen > sizeof(request.address)) { fail(RequestEnvelope); return request; }
        request.addressSize = raw.msg_namelen;
        std::memcpy(&request.address, raw.msg_name, request.addressSize);
        if (request.address.sun_family != AF_UNIX) { fail(RequestEnvelope); return request; }
#define READ_REQUEST(name) \
        dserver_rpc_call_##name##_t body{}; \
        if (message.data().size() != sizeof(body)) { fail(RequestEnvelope); return request; } \
        std::memcpy(&body, message.data().data(), sizeof(body)); \
        request.processIdentity = body.body.process_identity; \
        request.attempt = body.body.exec_attempt
        if (request.header.number == dserver_callnum_exec_checkin) {
            READ_REQUEST(exec_checkin);
        } else if (request.header.number == dserver_callnum_exec_startup) {
            READ_REQUEST(exec_startup);
            request.phase = body.body.phase;
        } else { READ_REQUEST(exec_complete); }
#undef READ_REQUEST
    } catch (...) { fail(ObserverException); }
    return request;
}

void recordRequest(const Request& request, const std::shared_ptr<Call>& call) noexcept {
    if (!request.selected) return;
    try {
        auto thread = call ? call->thread() : nullptr;
        auto process = thread ? thread->process() : nullptr;
        if (!call || static_cast<dserver_callnum_t>(call->number()) != request.header.number ||
            !thread || !process || process->id() != observer.nativePid ||
            thread->id() != observer.nativePid || process->eternalID() != observer.processIdentity ||
            thread->eternalID() != observer.threadIdentity ||
            request.header.pid != observer.namespacePid || request.header.tid != observer.namespaceTid ||
            request.processIdentity != observer.processIdentity || !request.attempt ||
            request.header.architecture != dserver_rpc_architecture_x86_64) {
            fail(RequestIdentity); return;
        }
        std::lock_guard lock(observer.mutex);
        if (!sameOwner(observer.process, process) || !sameOwner(observer.thread, thread) ||
            (observer.routeAttempt && observer.routeAttempt != request.attempt)) {
            fail(RequestIdentity); return;
        }
        observer.routeAttempt = request.attempt;
        auto& value = observer.value;
        if (request.header.number == dserver_callnum_exec_checkin) {
            if (++value.exec_checkin_count != 1) { fail(DuplicateRequest); return; }
            observer.checkin = call;
            observer.replyAddress = request.address;
            observer.replyAddressSize = request.addressSize;
            value.exec_checkin_factory_bound = true;
            value.request_process_identity = request.processIdentity;
            value.request_attempt = request.attempt;
            value.request_architecture = request.header.architecture;
            value.request_pid = request.header.pid;
            value.request_tid = request.header.tid;
            value.credential_pid = request.credentials.pid;
            value.credential_uid = request.credentials.uid;
            value.credential_gid = request.credentials.gid;
        } else if (request.header.number == dserver_callnum_exec_startup) {
            switch (request.phase) {
                case dserver_exec_startup_bind: ++value.startup_bind_count; break;
                case dserver_exec_startup_admit: ++value.startup_admit_count; break;
                case dserver_exec_startup_confirm: ++value.startup_confirm_count; break;
                default: fail(RequestEnvelope); break;
            }
        } else { ++value.exec_complete_count; }
    } catch (...) { fail(ObserverException); }
}

bool beforeSubmission(const BlockingWorkOptions& options) noexcept {
    if (!observer.enabled.load(std::memory_order_acquire) ||
        options.provenance.phase != BlockingWorkPhase::ReplacementCapture ||
        options.provenance.kind != BlockingWorkKind::CaptureMemory ||
        options.provenance.processIdentity != observer.processIdentity ||
        options.provenance.threadIdentity != observer.threadIdentity) return false;
    try {
        // All owners and locks here end before real submission can suspend
        // and discard its microthread stack. Persistent observation is weak.
        auto thread = Thread::currentThread();
        auto process = thread ? thread->process() : nullptr;
        auto call = thread ? thread->activeCall() : nullptr;
        if (!thread || !process || !call || thread->isDead() ||
            call->number() != Call::Number::ExecCheckin ||
            process->id() != observer.nativePid || thread->id() != observer.nativePid) {
            fail(SubmissionIdentity); return true;
        }
        RetainedImageMemoryFixture::ReplacementCaptureObservation current;
        const int status = RetainedImageMemoryFixture::observeReplacementCapture(
            *process, thread, options.provenance, options.cancellationDomain, current);
        std::lock_guard lock(observer.mutex);
        auto& value = observer.value;
        if (++value.replacement_capture_count != 1) { fail(DuplicateSubmission); return true; }
        value.active_call_matches_request = sameOwner(observer.checkin, call) &&
            value.exec_checkin_factory_bound && value.exec_checkin_count == 1;
        if (!sameOwner(observer.process, process) || !sameOwner(observer.thread, thread) ||
            !value.active_call_matches_request || options.provenance.attempt != value.request_attempt) {
            fail(SubmissionIdentity); return true;
        }
        value.current_selection_observed = status == 0 && current.current;
        value.capture_unpublished = status == 0 && current.unpublished;
        value.supplied_domain_matches_selected = status == 0 && current.suppliedDomainMatchesSelected;
        value.image_sequence = options.provenance.imageSequence;
        value.exec_sequence = options.provenance.execSequence;
        if (!value.current_selection_observed || !value.capture_unpublished ||
            !value.supplied_domain_matches_selected) { fail(Selection); return true; }
        observer.attempt = current.attempt;
        observer.domain = current.domain;
        observer.provenance = options.provenance;
        const auto activity = options.cancellationDomain->activity();
        value.domain_idle_before = !activity.sealed && activity.outstanding == 0;
        if (!value.domain_idle_before) { fail(DomainNotIdle); return true; }
        if (value.mode == NativeSubmissionObserver::Mode::RefuseReplacementCapture) {
            value.seal_attempted = true;
            value.seal_succeeded = options.cancellationDomain->trySealIdle();
            if (!value.seal_succeeded) fail(Seal);
        }
    } catch (...) { fail(ObserverException); }
    return true;
}

void afterSubmission(const BlockingSubmission& submission) noexcept {
    try {
        const auto admission = submission.admission();
        const bool refused = admission == BlockingWorkAdmission::Sealed;
        std::shared_ptr<Process> process;
        std::shared_ptr<Thread> thread;
        std::shared_ptr<BlockingCancellationDomain> domain;
        BlockingWorkProvenance provenance;
        {
            std::lock_guard lock(observer.mutex);
            auto& value = observer.value;
            switch (admission) {
                case BlockingWorkAdmission::Accepted:
                    value.admission_observed = NativeSubmissionObserver::Admission::Accepted; break;
                case BlockingWorkAdmission::Sealed:
                    value.admission_observed = NativeSubmissionObserver::Admission::Sealed; break;
                case BlockingWorkAdmission::Exhausted:
                    value.admission_observed = NativeSubmissionObserver::Admission::Exhausted; break;
            }
            value.completed = submission.completed();
            const bool expectedRefusal = value.mode == NativeSubmissionObserver::Mode::RefuseReplacementCapture;
            if ((expectedRefusal && (!refused || value.completed)) ||
                (!expectedRefusal && (admission != BlockingWorkAdmission::Accepted || !value.completed)))
                fail(UnexpectedAdmission);
            if (!refused) return;
            process = observer.process.lock();
            thread = observer.thread.lock();
            domain = observer.domain.lock();
            provenance = observer.provenance;
        }
        // The real refused result still retains submitted work at this point.
        RetainedImageMemoryFixture::ReplacementCaptureObservation current;
        const auto call = thread ? thread->activeCall() : nullptr;
        const int status = process && thread && !thread->isDead() && domain ?
            RetainedImageMemoryFixture::observeReplacementCapture(
                *process, thread, provenance, domain, current) : -ESRCH;
        std::lock_guard lock(observer.mutex);
        observer.value.current_after_refusal = status == 0 && current.current &&
            current.suppliedDomainMatchesSelected && call && sameOwner(observer.checkin, call) &&
            sameOwner(observer.attempt, current.attempt) && sameOwner(observer.domain, current.domain);
        observer.value.unpublished_after_refusal = status == 0 && current.unpublished;
        if (!observer.value.current_after_refusal || !observer.value.unpublished_after_refusal) fail(Selection);
    } catch (...) { fail(ObserverException); }
}

void observeSent(mmsghdr* messages, unsigned int count) noexcept {
    if (!observer.enabled.load(std::memory_order_acquire)) return;
    try {
        std::lock_guard lock(observer.mutex);
        if (!observer.value.exec_checkin_factory_bound) return;
        for (unsigned int index = 0; index < count; ++index) {
            const auto& message = messages[index];
            const auto& raw = message.msg_hdr;
            if (!raw.msg_name || raw.msg_namelen != observer.replyAddressSize ||
                std::memcmp(raw.msg_name, &observer.replyAddress, raw.msg_namelen)) continue;
            if (raw.msg_iovlen != 1 || !raw.msg_iov || !raw.msg_iov[0].iov_base ||
                raw.msg_iov[0].iov_len < sizeof(dserver_rpc_replyhdr_t)) {
                fail(ReplyEnvelope); continue;
            }
            dserver_rpc_replyhdr_t reply{};
            std::memcpy(&reply, raw.msg_iov[0].iov_base, sizeof(reply));
            if (reply.number != dserver_callnum_exec_checkin) continue;
            if (raw.msg_iov[0].iov_len != sizeof(reply) || message.msg_len != sizeof(reply)) {
                fail(ReplyEnvelope); continue;
            }
            auto& value = observer.value;
            if (++value.sent_exec_checkin_replies != 1) fail(DuplicateReply);
            value.reply_code = reply.code;
            value.reply_destination_matched = true;
        }
    } catch (...) { fail(ObserverException); }
}
} // namespace

namespace NativeSubmissionObserver {
bool arm(Mode mode, const std::shared_ptr<Process>& process,
    const std::shared_ptr<Thread>& thread, int nativePid) noexcept {
    try {
        std::lock_guard lock(observer.mutex);
        if (observer.enabled.load(std::memory_order_relaxed) ||
            (mode != Mode::Observe && mode != Mode::RefuseReplacementCapture) ||
            !process || !thread || nativePid <= 0 || process->id() != nativePid ||
            thread->id() != nativePid || thread->process() != process ||
            thread->nsid() != process->nsid()) { fail(InvalidArm); return false; }
        observer.process = process;
        observer.thread = thread;
        observer.nativePid = nativePid;
        observer.namespacePid = process->nsid();
        observer.namespaceTid = thread->nsid();
        observer.processIdentity = process->eternalID();
        observer.threadIdentity = thread->eternalID();
        observer.value.armed = true;
        observer.value.mode = mode;
        observer.value.native_pid = nativePid;
        observer.value.process_identity = observer.processIdentity;
        observer.value.thread_identity = observer.threadIdentity;
        observer.enabled.store(true, std::memory_order_release);
        return true;
    } catch (...) { fail(ObserverException); return false; }
}

Snapshot snapshot() noexcept {
    Snapshot value;
    try {
        std::lock_guard lock(observer.mutex);
        value = observer.value;
        value.weak_process_expired = value.armed && observer.process.expired();
        value.weak_thread_expired = value.armed && observer.thread.expired();
        value.weak_attempt_expired = value.current_selection_observed && observer.attempt.expired();
        value.weak_domain_expired = value.supplied_domain_matches_selected && observer.domain.expired();
    } catch (...) { fail(ObserverException); }
    value.failure = observer.failure.load(std::memory_order_relaxed);
    value.failed = value.failure != 0;
    return value;
}

bool ownersExpired() noexcept {
    const auto value = snapshot();
    return value.armed && !value.failed && value.weak_process_expired && value.weak_thread_expired &&
        value.weak_attempt_expired && value.weak_domain_expired;
}
} // namespace NativeSubmissionObserver

// The builder checks exact ABI names, object relocations and final calls in
// both native executables. Production darlingserver links no such wrappers.
BlockingSubmission realSubmit(BlockingWorkOptions, std::function<void(const BlockingCancellation&)>)
    asm("__real__ZN13DarlingServer6Thread14submitBlockingENS_19BlockingWorkOptionsESt8functionIFvRKNS_20BlockingCancellationEEE");
BlockingSubmission wrappedSubmit(BlockingWorkOptions, std::function<void(const BlockingCancellation&)>)
    asm("__wrap__ZN13DarlingServer6Thread14submitBlockingENS_19BlockingWorkOptionsESt8functionIFvRKNS_20BlockingCancellationEEE");
BlockingSubmission wrappedSubmit(BlockingWorkOptions options,
    std::function<void(const BlockingCancellation&)> callback) {
    const bool selected = beforeSubmission(options);
    auto result = realSubmit(std::move(options), std::exchange(callback, nullptr));
    if (selected) afterSubmission(result);
    return result;
}

std::shared_ptr<Call> realCallFromMessage(Message&&)
    asm("__real__ZN13DarlingServer4Call15callFromMessageEONS_7MessageE");
std::shared_ptr<Call> wrappedCallFromMessage(Message&&)
    asm("__wrap__ZN13DarlingServer4Call15callFromMessageEONS_7MessageE");
std::shared_ptr<Call> wrappedCallFromMessage(Message&& message) {
    const auto request = readRequest(message);
    auto result = realCallFromMessage(std::move(message));
    recordRequest(request, result);
    return result;
}

extern "C" int __real_sendmmsg(int, mmsghdr*, unsigned int, int);
extern "C" int __wrap_sendmmsg(int descriptor, mmsghdr* messages, unsigned int count, int flags) {
    const int result = __real_sendmmsg(descriptor, messages, count, flags);
    const int savedError = errno;
    if (result > 0 && static_cast<unsigned int>(result) <= count)
        observeSent(messages, static_cast<unsigned int>(result));
    errno = savedError;
    return result;
}
