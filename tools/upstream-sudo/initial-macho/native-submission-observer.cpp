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
#include <cstdio>
#include <unistd.h>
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
    ReturnOrder, ReturnGate, ReturnCheckpoint,
};
using ReturnRpc = NativeSubmissionObserver::ReturnRpc;
constexpr size_t rpcIndex(ReturnRpc kind) { return static_cast<size_t>(kind); }
struct ReturningRoute {
    dserver_callnum_t number{};
    ReturnRpc kind = ReturnRpc::Checkout;
    size_t attemptIndex = 0;
    sockaddr_un address{};
    socklen_t addressSize = 0;
    std::weak_ptr<Call> call;
    bool sent = false;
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
    bool returning = false;
    NativeSubmissionObserver::ReturningSnapshot returned;
    NativeSubmissionObserver::ReturnStageCallback returnStage = nullptr;
    // One A checkout/bind/cancel and one B checkout/bind/checkin/admit/
    // confirm/complete. A fixed table cannot grow with guest traffic.
    std::array<ReturningRoute, 9> returnRoutes{};
    size_t returnRouteCount = 0;
    std::array<std::weak_ptr<const void>, 2> returnAttempts;
    std::array<std::weak_ptr<BlockingCancellationDomain>, 2> returnDomains;
    bool returnBindSentPending = false;
    dserver_process_info_t initialCredentials{};
    bool initialTaint = false;
};
Observer observer;
NativeSubmissionObserver::InitialReplyGate initialReplyGate;
std::atomic<int> initialReplyPid{0};

// pushCallReply has not acquired the Thread or MessageQueue lock yet.
// The actual Checkin implementation publishes the initial filesystem and
// memory owner before _sendReply. While the guest still awaits its reply,
// let the independent fixture observer finish its existing live checks.
void beforeInitialReply(Thread* thread, const std::shared_ptr<Call>& call, Message& reply) noexcept {
    const int pid = initialReplyPid.load(std::memory_order_acquire);
    if (!pid || !thread || thread->id() != pid || !call ||
            static_cast<dserver_callnum_t>(call->number()) != dserver_callnum_checkin) return;
    dserver_rpc_replyhdr_t header{};
    if (reply.data().size() < sizeof(header)) {
        std::fputs("FAIL initial check-in observation: incomplete reply\n", stderr);
        _exit(1);
    }
    std::memcpy(&header, reply.data().data(), sizeof(header));
    if (header.number != dserver_callnum_checkin || header.code != 0) return;
    if (call->thread().get() != thread || thread->nsid() != 1 ||
            !initialReplyGate.wait(std::chrono::seconds(5))) {
        std::fputs("FAIL initial check-in observation: live owner gate did not complete\n", stderr);
        _exit(1);
    }
}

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
    bool managedCheckout = false;
};

NativeSubmissionObserver::ReturningAttempt& returningAttempt(size_t index) {
    return index ? observer.returned.attempt_b : observer.returned.attempt_a;
}
void recordReturningRequest(const Request&, const std::shared_ptr<Call>&) noexcept;
bool beforeReturningSubmission(const BlockingWorkOptions&) noexcept;
void afterReturningSubmission(const BlockingSubmission&) noexcept;
void beforeReturningReply(Thread*, const std::shared_ptr<Call>&, Message&) noexcept;
void beforeReturningSend(mmsghdr*, unsigned int) noexcept;
void observeReturningSent(mmsghdr*, unsigned int) noexcept;

Request readRequest(const Message& message) noexcept {
    Request request;
    try {
        if (!observer.enabled.load(std::memory_order_acquire) ||
            message.data().size() < sizeof(request.header)) return request;
        std::memcpy(&request.header, message.data().data(), sizeof(request.header));
        if (request.header.number != dserver_callnum_exec_checkin &&
            request.header.number != dserver_callnum_exec_startup &&
            request.header.number != dserver_callnum_exec_complete &&
            !(observer.returning && (request.header.number == dserver_callnum_checkout ||
                request.header.number == dserver_callnum_exec_cancel))) return request;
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
        if (request.header.number == dserver_callnum_checkout) {
            dserver_rpc_call_checkout_t body{};
            if (message.data().size() != sizeof(body)) { fail(RequestEnvelope); return request; }
            std::memcpy(&body, message.data().data(), sizeof(body));
            request.managedCheckout = body.body.executing_macho && body.body.exec_listener_pipe >= 0 &&
                body.body.image_fd >= 0;
        } else if (request.header.number == dserver_callnum_exec_cancel) {
            READ_REQUEST(exec_cancel);
        } else if (request.header.number == dserver_callnum_exec_checkin) {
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
    if (observer.returning) { recordReturningRequest(request, call); return; }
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
    if (observer.returning) return beforeReturningSubmission(options);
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
    if (observer.returning) { afterReturningSubmission(submission); return; }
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
    if (observer.returning) { observeReturningSent(messages, count); return; }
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

void recordReturningRequest(const Request& request, const std::shared_ptr<Call>& call) noexcept {
    try {
        auto thread = call ? call->thread() : nullptr;
        auto process = thread ? thread->process() : nullptr;
        const bool checkout = request.header.number == dserver_callnum_checkout;
        if (!call || static_cast<dserver_callnum_t>(call->number()) != request.header.number ||
            !thread || !process || thread->isDead() || process->id() != observer.nativePid ||
            thread->id() != observer.nativePid || process->eternalID() != observer.processIdentity ||
            thread->eternalID() != observer.threadIdentity ||
            request.header.pid != observer.namespacePid || request.header.tid != observer.namespaceTid ||
            request.header.architecture != dserver_rpc_architecture_x86_64 ||
            (checkout ? !request.managedCheckout :
                request.processIdentity != observer.processIdentity || !request.attempt)) {
            fail(RequestIdentity); return;
        }
        // Capture before dispatch, outside the observer and reply locks.
        // A successful RPC alone cannot attest the live pre-completion state.
        const bool completing = request.header.number == dserver_callnum_exec_complete;
        if (completing) {
            RetainedImageMemoryFixture::SelectedExecObservation before{};
            const auto& prior = observer.initialCredentials;
            if (RetainedImageMemoryFixture::observeBeforeCompletion(*process, thread,
                    request.processIdentity, request.attempt, before) ||
                before.lastExecAttempt != request.attempt || before.tainted != observer.initialTaint ||
                !NativeSubmissionObserver::sameCommittedIDs(before.credentials, prior) ||
                !NativeSubmissionObserver::sameGroups(before.credentials, prior)) {
                fail(ReturnCheckpoint); return;
            }
        }
        std::lock_guard lock(observer.mutex);
        if (!sameOwner(observer.process, process) || !sameOwner(observer.thread, thread)) {
            fail(RequestIdentity); return;
        }
        auto& value = observer.returned;
        size_t index = 0;
        ReturnRpc kind = ReturnRpc::Checkout;
        if (checkout) {
            if (value.attempt_a.rpc[rpcIndex(ReturnRpc::Checkout)].requests) {
                if (!value.retry_released) { fail(ReturnOrder); return; }
                index = 1;
            }
        } else {
            if (request.attempt == value.attempt_a.attempt) index = 0;
            else if (request.attempt == value.attempt_b.attempt) index = 1;
            else { fail(RequestIdentity); return; }
            if (request.header.number == dserver_callnum_exec_cancel) kind = ReturnRpc::Cancel;
            else if (request.header.number == dserver_callnum_exec_checkin) kind = ReturnRpc::Checkin;
            else if (request.header.number == dserver_callnum_exec_complete) kind = ReturnRpc::Complete;
            else if (request.phase == dserver_exec_startup_bind) kind = ReturnRpc::Bind;
            else if (request.phase == dserver_exec_startup_admit) kind = ReturnRpc::Admit;
            else if (request.phase == dserver_exec_startup_confirm) kind = ReturnRpc::Confirm;
            else { fail(RequestEnvelope); return; }
            if ((!index && kind != ReturnRpc::Bind && kind != ReturnRpc::Cancel) ||
                (index && kind == ReturnRpc::Cancel)) { fail(ReturnOrder); return; }
        }
        if (!index && checkout) {
            value.request_pid = request.header.pid;
            value.request_tid = request.header.tid;
            value.request_architecture = request.header.architecture;
            value.credential_pid = request.credentials.pid;
            value.credential_uid = request.credentials.uid;
            value.credential_gid = request.credentials.gid;
        } else if (value.request_pid != request.header.pid || value.request_tid != request.header.tid ||
            value.request_architecture != request.header.architecture ||
            value.credential_pid != request.credentials.pid || value.credential_uid != request.credentials.uid ||
            value.credential_gid != request.credentials.gid) { fail(RequestIdentity); return; }
        if (completing) {
            if (index != 1 || !value.retry_released || value.replacement_submission.pre_completion_credentials_same) {
                fail(ReturnOrder); return;
            }
            value.replacement_submission.pre_completion_credentials_same = true;
        }
        auto& rpc = returningAttempt(index).rpc[rpcIndex(kind)];
        if (++rpc.requests != 1 || observer.returnRouteCount == observer.returnRoutes.size()) {
            fail(DuplicateRequest); return;
        }
        rpc.authenticated = true;
        auto& route = observer.returnRoutes[observer.returnRouteCount++];
        route.number = request.header.number;
        route.kind = kind;
        route.attemptIndex = index;
        route.address = request.address;
        route.addressSize = request.addressSize;
        route.call = call;
    } catch (...) { fail(ObserverException); }
}

bool returningReply(const mmsghdr& message, dserver_rpc_replyhdr_t& header, const void*& bytes,
    size_t& size) noexcept {
    const auto& raw = message.msg_hdr;
    if (raw.msg_iovlen != 1 || !raw.msg_iov || !raw.msg_iov[0].iov_base ||
        raw.msg_iov[0].iov_len < sizeof(header)) return false;
    bytes = raw.msg_iov[0].iov_base;
    size = raw.msg_iov[0].iov_len;
    std::memcpy(&header, bytes, sizeof(header));
    return true;
}

// Called with observer.mutex held. Replies have no attempt field except
// Checkout; the authenticated request owns the exact destination/phase route.
int returningRoute(const msghdr& raw, dserver_callnum_t number) noexcept {
    bool alreadySent = false;
    for (size_t index = 0; index < observer.returnRouteCount; ++index) {
        const auto& route = observer.returnRoutes[index];
        if (route.number == number && raw.msg_name && raw.msg_namelen == route.addressSize &&
            !std::memcmp(raw.msg_name, &route.address, route.addressSize)) {
            if (!route.sent) return static_cast<int>(index);
            alreadySent = true;
        }
    }
    if (alreadySent) fail(DuplicateReply);
    return -1;
}

bool validateReturningReply(const ReturningRoute& route, const dserver_rpc_replyhdr_t& header,
    const void* bytes, size_t size) noexcept {
    if (header.code != 0) { fail(ReplyEnvelope); return false; }
    if (route.kind == ReturnRpc::Checkout) {
        if (size != sizeof(dserver_rpc_reply_checkout_t)) { fail(ReplyEnvelope); return false; }
        dserver_rpc_reply_checkout_t reply{};
        std::memcpy(&reply, bytes, sizeof(reply));
        if (reply.body.process_identity != observer.processIdentity ||
            reply.body.exec_attempt != route.attemptIndex + 1) { fail(RequestIdentity); return false; }
        return true;
    }
    if (route.kind == ReturnRpc::Bind || route.kind == ReturnRpc::Admit || route.kind == ReturnRpc::Confirm) {
        if (size != sizeof(dserver_rpc_reply_exec_startup_t)) { fail(ReplyEnvelope); return false; }
        dserver_rpc_reply_exec_startup_t reply{};
        std::memcpy(&reply, bytes, sizeof(reply));
        if (reply.body.contract_version != DSERVER_EXEC_STARTUP_CONTRACT_VERSION ||
            reply.body.disposition != dserver_exec_startup_ordinary_restore ||
            !dserver_exec_startup_root_valid(reply.body.runtime_root, reply.body.runtime_root_length)) {
            fail(ReplyEnvelope); return false;
        }
        return true;
    }
    if (size != sizeof(dserver_rpc_replyhdr_t)) { fail(ReplyEnvelope); return false; }
    return true;
}

void beforeReturningReply(Thread* replyThread, const std::shared_ptr<Call>& expectedCall,
    Message& message) noexcept {
    if (!observer.enabled.load(std::memory_order_acquire) || !observer.returning) return;
    bool gate = false;
    try {
        mmsghdr envelope{};
        envelope.msg_hdr = message.rawHeader();
        dserver_rpc_replyhdr_t header{};
        const void* bytes = nullptr; size_t size = 0;
        if (!returningReply(envelope, header, bytes, size)) return;
        ReturningRoute route;
        uint64_t attempt = 0;
        {
            std::lock_guard lock(observer.mutex);
            const int found = returningRoute(envelope.msg_hdr, header.number);
            if (found < 0) return;
            route = observer.returnRoutes[found];
            if (route.kind != ReturnRpc::Bind) return;
            if (!expectedCall || !sameOwner(route.call, expectedCall) ||
                static_cast<dserver_callnum_t>(expectedCall->number()) != route.number) {
                fail(RequestIdentity); return;
            }
            if (!validateReturningReply(route, header, bytes, size)) return;
            const auto& row = returningAttempt(route.attemptIndex);
            if (row.rpc[rpcIndex(ReturnRpc::Checkout)].sent_replies != 1 ||
                row.pending_selected_observed) { fail(ReturnOrder); return; }
            attempt = row.attempt;
        }
        RetainedImageMemoryFixture::PendingExecObservation pending;
        {
            auto process = observer.process.lock();
            auto thread = observer.thread.lock();
            if (!process || !thread || replyThread != thread.get() ||
                expectedCall->thread() != thread || thread->process() != process ||
                thread->isDead() || process->isDead() ||
                process->eternalID() != observer.processIdentity ||
                thread->eternalID() != observer.threadIdentity ||
                RetainedImageMemoryFixture::observePendingExec(*process, thread,
                    observer.processIdentity, attempt, pending)) { fail(Selection); return; }
        }
        {
            std::lock_guard lock(observer.mutex);
            auto& row = returningAttempt(route.attemptIndex);
            if (row.rpc[rpcIndex(ReturnRpc::Checkout)].sent_replies != 1 ||
                row.pending_selected_observed) { fail(ReturnOrder); return; }
            row.image_sequence_at_bind = pending.imageSequence;
            row.exec_sequence_at_bind = pending.execSequence;
            row.pending_selected_observed = true;
            row.credential_plan_observed = pending.credentialPlan;
            row.startup_bound_observed = pending.startupBound;
            row.source_device = pending.sourceDevice;
            row.source_inode = pending.sourceInode;
            row.source_size = pending.sourceSize;
            row.source_digest = pending.sourceDigest;
            observer.returnAttempts[route.attemptIndex] = pending.attempt;
            observer.returnDomains[route.attemptIndex] = pending.domain;
            if (!route.attemptIndex) {
                if (++observer.returned.bind_gate_count != 1) fail(ReturnGate);
                else gate = true;
            }
        }
        // The real Bind has returned, but pushCallReply has not yet acquired
        // its Thread lock or entered MessageQueue. All observation locks and
        // temporary strong Process/Thread/attempt owners have retired before
        // this bounded controller wait. The reply itself is still untouched.
        if (gate && (!observer.returnStage ||
            !observer.returnStage(NativeSubmissionObserver::ReturnStage::Bind,
                NativeSubmissionObserver::returningSnapshot()))) fail(ReturnGate);
    } catch (...) { fail(ObserverException); }
}

void beforeReturningSend(mmsghdr* messages, unsigned int count) noexcept {
    if (!observer.enabled.load(std::memory_order_acquire) || !observer.returning) return;
    try {
        // A direct send still owns the caller's Thread lock, and every send
        // owns MessageQueue's lock. Only wire data and observer state belong
        // here: taking Process/Thread locks would recurse or invert that order.
        std::lock_guard lock(observer.mutex);
        for (unsigned int index = 0; index < count; ++index) {
            dserver_rpc_replyhdr_t header{};
            const void* bytes = nullptr; size_t size = 0;
            if (!returningReply(messages[index], header, bytes, size)) continue;
            const int found = returningRoute(messages[index].msg_hdr, header.number);
            if (found < 0) continue;
            const auto& route = observer.returnRoutes[found];
            if (!validateReturningReply(route, header, bytes, size)) continue;
            auto& row = returningAttempt(route.attemptIndex);
            if (route.kind == ReturnRpc::Checkout) {
                // Publish the offered tuple before the kernel can let the
                // client send Bind. Only observeReturningSent counts it as
                // accepted; the outbox serializes that acceptance observation.
                row.attempt = route.attemptIndex + 1;
            } else if (route.kind == ReturnRpc::Bind &&
                (!row.pending_selected_observed ||
                    row.rpc[rpcIndex(ReturnRpc::Checkout)].sent_replies != 1 ||
                    (!route.attemptIndex && observer.returned.bind_gate_count != 1))) {
                fail(ReturnOrder);
            }
        }
    } catch (...) { fail(ObserverException); }
}

void observeReturningSent(mmsghdr* messages, unsigned int count) noexcept {
    try {
        {
            std::lock_guard lock(observer.mutex);
            for (unsigned int index = 0; index < count; ++index) {
                dserver_rpc_replyhdr_t header{};
                const void* bytes = nullptr; size_t size = 0;
                if (!returningReply(messages[index], header, bytes, size)) continue;
                const int found = returningRoute(messages[index].msg_hdr, header.number);
                if (found < 0) continue;
                auto& route = observer.returnRoutes[found];
                if (messages[index].msg_len != size || !validateReturningReply(route, header, bytes, size)) {
                    fail(ReplyEnvelope); continue;
                }
                route.sent = true;
                auto& row = returningAttempt(route.attemptIndex);
                auto& rpc = row.rpc[rpcIndex(route.kind)];
                if (++rpc.sent_replies != 1) fail(DuplicateReply);
                rpc.reply_code = header.code;
                rpc.destination_matched = true;
                if (!route.attemptIndex && route.kind == ReturnRpc::Bind) {
                    if (observer.returned.bind_gate_count != 1 ||
                        observer.returnBindSentPending ||
                        observer.returned.bind_sent_stage_count) fail(ReturnGate);
                    else observer.returnBindSentPending = true;
                }
            }
        }
        // The existing native fixture loop delivers the notification after
        // these sender locks are released, with a fresh live-owner snapshot.
    } catch (...) { fail(ObserverException); }
}

bool beforeReturningSubmission(const BlockingWorkOptions& options) noexcept {
    try {
        auto thread = Thread::currentThread();
        auto process = thread ? thread->process() : nullptr;
        auto call = thread ? thread->activeCall() : nullptr;
        if (!thread || !process || !call || thread->isDead() || call->number() != Call::Number::ExecCheckin ||
            process->id() != observer.nativePid || thread->id() != observer.nativePid) {
            fail(SubmissionIdentity); return true;
        }
        RetainedImageMemoryFixture::ReplacementCaptureObservation current;
        const int status = RetainedImageMemoryFixture::observeReplacementCapture(*process, thread,
            options.provenance, options.cancellationDomain, current);
        std::lock_guard lock(observer.mutex);
        auto& value = observer.returned.replacement_submission;
        if (++value.capture_count != 1 || !observer.returned.retry_released) {
            fail(DuplicateSubmission); return true;
        }
        for (size_t index = 0; index < observer.returnRouteCount; ++index) {
            const auto& route = observer.returnRoutes[index];
            if (route.attemptIndex == 1 && route.kind == ReturnRpc::Checkin)
                value.active_call_matches_request = sameOwner(route.call, call);
        }
        value.attempt = options.provenance.attempt;
        value.image_sequence = options.provenance.imageSequence;
        value.exec_sequence = options.provenance.execSequence;
        value.current_selection_observed = status == 0 && current.current;
        value.capture_unpublished = status == 0 && current.unpublished;
        value.supplied_domain_matches_selected = status == 0 && current.suppliedDomainMatchesSelected;
        if (options.cancellationDomain) {
            const auto activity = options.cancellationDomain->activity();
            value.domain_idle_before = !activity.sealed && !activity.outstanding;
        }
        if (!sameOwner(observer.process, process) || !sameOwner(observer.thread, thread) ||
            value.attempt != observer.returned.attempt_b.attempt || value.attempt != 2 ||
            value.image_sequence != value.attempt || value.exec_sequence != value.attempt ||
            !value.active_call_matches_request || !value.current_selection_observed || !value.capture_unpublished ||
            !value.supplied_domain_matches_selected || !value.domain_idle_before ||
            !sameOwner(observer.returnAttempts[1], current.attempt) ||
            !sameOwner(observer.returnDomains[1], current.domain)) fail(Selection);
    } catch (...) { fail(ObserverException); }
    return true;
}

void afterReturningSubmission(const BlockingSubmission& submission) noexcept {
    try {
        std::lock_guard lock(observer.mutex);
        auto& value = observer.returned.replacement_submission;
        switch (submission.admission()) {
            case BlockingWorkAdmission::Accepted: value.admission_observed = NativeSubmissionObserver::Admission::Accepted; break;
            case BlockingWorkAdmission::Sealed: value.admission_observed = NativeSubmissionObserver::Admission::Sealed; break;
            case BlockingWorkAdmission::Exhausted: value.admission_observed = NativeSubmissionObserver::Admission::Exhausted; break;
        }
        value.completed = submission.completed();
        if (submission.admission() != BlockingWorkAdmission::Accepted || !value.completed) fail(UnexpectedAdmission);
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

bool sameCommittedIDs(const dserver_process_info& current, const dserver_process_info& prior) noexcept {
    return current.eternal_id == prior.eternal_id && current.real_uid == prior.real_uid &&
        current.effective_uid == prior.effective_uid && current.saved_uid == prior.saved_uid &&
        current.real_gid == prior.real_gid && current.effective_gid == prior.effective_gid &&
        current.saved_gid == prior.saved_gid && current.is_64_bit == prior.is_64_bit;
}

bool sameGroups(const dserver_process_info& current, const dserver_process_info& prior) noexcept {
    return current.group_count <= DSERVER_GROUPS_MAX && current.group_count == prior.group_count &&
        std::equal(current.groups, current.groups + current.group_count, prior.groups);
}

bool armReturning(const std::shared_ptr<Process>& process, const std::shared_ptr<Thread>& thread,
    int nativePid, ReturnStageCallback callback,
    const dserver_process_info& initial, bool tainted) noexcept {
    try {
        std::lock_guard lock(observer.mutex);
        if (observer.enabled.load(std::memory_order_relaxed) || !callback ||
            !process || !thread || thread->isDead() || nativePid <= 0 || process->id() != nativePid ||
            thread->id() != nativePid || thread->process() != process || thread->nsid() != process->nsid()) {
            fail(InvalidArm); return false;
        }
        observer.process = process; observer.thread = thread;
        observer.nativePid = nativePid;
        observer.namespacePid = process->nsid(); observer.namespaceTid = thread->nsid();
        observer.processIdentity = process->eternalID(); observer.threadIdentity = thread->eternalID();
        if (initial.eternal_id != process->eternalID() || initial.group_count > DSERVER_GROUPS_MAX) {
            fail(InvalidArm); return false;
        }
        observer.initialCredentials = initial;
        observer.initialTaint = tainted;
        observer.returning = true; observer.returnStage = callback;
        observer.returned.armed = true;
        observer.returned.native_pid = nativePid;
        observer.returned.process_identity = observer.processIdentity;
        observer.returned.thread_identity = observer.threadIdentity;
        observer.enabled.store(true, std::memory_order_release);
        return true;
    } catch (...) { fail(ObserverException); return false; }
}

ReturningSnapshot returningSnapshot() noexcept {
    ReturningSnapshot value;
    try {
        {
            std::lock_guard lock(observer.mutex);
            value = observer.returned;
            for (size_t index = 0; index < 2; ++index) {
                auto& row = index ? value.attempt_b : value.attempt_a;
                row.weak_attempt_expired = row.pending_selected_observed && observer.returnAttempts[index].expired();
                row.weak_domain_expired = row.pending_selected_observed && observer.returnDomains[index].expired();
            }
        }
        auto process = observer.process.lock();
        auto thread = observer.thread.lock();
        value.process_thread_alive = process && thread && !process->isDead() && !thread->isDead() &&
            thread->process() == process && process->eternalID() == value.process_identity &&
            thread->eternalID() == value.thread_identity;
    } catch (...) { fail(ObserverException); }
    value.failure = observer.failure.load(std::memory_order_relaxed);
    value.failed = value.failure != 0;
    return value;
}

bool dispatchReturningStages() noexcept {
    if (!observer.enabled.load(std::memory_order_acquire) || !observer.returning) return true;
    try {
        {
            std::lock_guard lock(observer.mutex);
            if (observer.failure.load(std::memory_order_relaxed)) return false;
            if (!observer.returnBindSentPending) return true;
            if (observer.returned.bind_gate_count != 1 || observer.returned.bind_sent_stage_count ||
                observer.returned.attempt_a.rpc[rpcIndex(ReturnRpc::Bind)].sent_replies != 1) {
                fail(ReturnGate); return false;
            }
            observer.returnBindSentPending = false;
            observer.returned.bind_sent_stage_count = 1;
        }
        // Called only by the native fixture polling loop, outside the sender's
        // Thread and outbox locks. The controller keeps its ptrace hold until
        // this one-shot notification, so no Cancel can overtake the live check.
        if (!observer.returnStage || !observer.returnStage(ReturnStage::BindSent, returningSnapshot()))
            fail(ReturnGate);
    } catch (...) { fail(ObserverException); }
    return !observer.failure.load(std::memory_order_relaxed);
}

bool returningCheckpoint(ReturningCheckpoint checkpoint) noexcept {
    try {
        {
            std::lock_guard lock(observer.mutex);
            const auto& row = observer.returned.attempt_a;
            if (!observer.returning || observer.failure.load(std::memory_order_relaxed) ||
                observer.returned.bind_gate_count != 1 || observer.returned.bind_sent_stage_count != 1 ||
                observer.returnBindSentPending ||
                !row.pending_selected_observed || row.attempt != 1 ||
                row.rpc[rpcIndex(ReturnRpc::Checkout)].sent_replies != 1 ||
                row.rpc[rpcIndex(ReturnRpc::Bind)].sent_replies != 1 ||
                row.rpc[rpcIndex(ReturnRpc::Cancel)].sent_replies != 1 ||
                !checkpoint.idle_predecessor || !checkpoint.same_process_thread || !checkpoint.memory_owner_same ||
                !checkpoint.memory_identity_same || !checkpoint.committed_credentials_same || !checkpoint.groups_same ||
                !checkpoint.signing_same || !checkpoint.accepted_signing_same || !checkpoint.process_thread_alive ||
                checkpoint.image_sequence || checkpoint.last_exec_attempt != row.attempt ||
                observer.process.expired() || observer.thread.expired() ||
                !observer.returnAttempts[0].expired() || !observer.returnDomains[0].expired() ||
                observer.returned.attempt_b.rpc[rpcIndex(ReturnRpc::Checkout)].requests ||
                observer.returned.cancelled_stage_count) { fail(ReturnCheckpoint); return false; }
            checkpoint.weak_attempt_expired = checkpoint.weak_domain_expired = true;
            observer.returned.checkpoint = checkpoint;
            observer.returned.cancelled_stage_count = 1;
        }
        if (!observer.returnStage(ReturnStage::Cancelled, returningSnapshot())) { fail(ReturnGate); return false; }
        std::lock_guard lock(observer.mutex);
        if (observer.failure.load(std::memory_order_relaxed)) return false;
        observer.returned.retry_released = true;
        return true;
    } catch (...) { fail(ObserverException); return false; }
}

bool returningOwnersExpired() noexcept {
    const auto value = returningSnapshot();
    return value.armed && !value.failed && value.retry_released &&
        value.attempt_a.weak_attempt_expired && value.attempt_a.weak_domain_expired &&
        value.attempt_b.weak_attempt_expired && value.attempt_b.weak_domain_expired &&
        observer.process.expired() && observer.thread.expired();
}
bool armInitialReplyGate(int nativePid) noexcept {
    if (nativePid <= 0 || !initialReplyGate.arm()) return false;
    initialReplyPid.store(nativePid, std::memory_order_release);
    return true;
}
bool releaseInitialReplyGate() noexcept { return initialReplyGate.release(); }
bool initialReplyGatePassed() noexcept { return initialReplyGate.passed(); }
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

void realPushCallReply(Thread*, std::shared_ptr<Call>, Message&&)
    asm("__real__ZN13DarlingServer6Thread13pushCallReplyESt10shared_ptrINS_4CallEEONS_7MessageE");
void wrappedPushCallReply(Thread*, std::shared_ptr<Call>, Message&&)
    asm("__wrap__ZN13DarlingServer6Thread13pushCallReplyESt10shared_ptrINS_4CallEEONS_7MessageE");
void wrappedPushCallReply(Thread* thread, std::shared_ptr<Call> call, Message&& reply) {
    const int entryError = errno;
    beforeInitialReply(thread, call, reply);
    beforeReturningReply(thread, call, reply);
    errno = entryError;
    realPushCallReply(thread, std::move(call), std::move(reply));
}

extern "C" int __real_sendmmsg(int, mmsghdr*, unsigned int, int);
extern "C" int __wrap_sendmmsg(int descriptor, mmsghdr* messages, unsigned int count, int flags) {
    const int entryError = errno;
    beforeReturningSend(messages, count);
    errno = entryError;
    const int result = __real_sendmmsg(descriptor, messages, count, flags);
    const int savedError = errno;
    if (result > 0 && static_cast<unsigned int>(result) <= count)
        observeSent(messages, static_cast<unsigned int>(result));
    errno = savedError;
    return result;
}
