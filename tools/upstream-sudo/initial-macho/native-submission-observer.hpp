// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_INITIAL_NATIVE_SUBMISSION_OBSERVER_HPP
#define DARLING_INITIAL_NATIVE_SUBMISSION_OBSERVER_HPP

#include <cstdint>
#include <cstddef>
#include <array>
#include <memory>
#include <atomic>
#include <chrono>
#include <thread>

struct dserver_process_info;
namespace DarlingServer { class Process; class Thread; }

namespace NativeSubmissionObserver {

// One-shot, fixture-only rendezvous for the short-lived initial refusal cases.
// The observer releases only after observing the original live Process,
// Thread, credentials and memory. The successful check-in reply is not sent
// until then. No production code or guest refusal policy participates.
class InitialReplyGate {
    enum State : unsigned { Unarmed, Armed, Released, Passed, Failed };
    std::atomic<unsigned> state{Unarmed};
public:
    bool arm() noexcept {
        unsigned expected = Unarmed;
        return state.compare_exchange_strong(expected, Armed);
    }
    bool release() noexcept {
        unsigned expected = Armed;
        return state.compare_exchange_strong(expected, Released);
    }
    bool wait(std::chrono::milliseconds timeout) noexcept {
        const auto deadline = std::chrono::steady_clock::now() + timeout;
        for (;;) {
            unsigned expected = Released;
            if (state.compare_exchange_strong(expected, Passed)) return true;
            if (expected != Armed) return false;
            if (std::chrono::steady_clock::now() >= deadline) {
                // A timed-out gate must not be reopened by a late observer.
                state.store(Failed);
                return false;
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        }
    }
    bool passed() const noexcept { return state.load() == Passed; }
};
bool armInitialReplyGate(int nativePid) noexcept;
bool releaseInitialReplyGate() noexcept;
bool initialReplyGatePassed() noexcept;

// Linked only into initial-macho-test. Observe is the matched, unsealed
// control; RefuseReplacementCapture seals one actual idle attempt domain.
enum class Mode : uint32_t { Observe = 0, RefuseReplacementCapture = 1 };
enum class Admission : uint32_t { None = 0, Accepted = 1, Sealed = 2, Exhausted = 3 };

struct Snapshot {
    bool armed = false;
    bool failed = false;
    uint32_t failure = 0;
    Mode mode = Mode::Observe;
    uint64_t process_identity = 0;
    uint64_t thread_identity = 0;
    int32_t native_pid = 0;
    uint32_t exec_checkin_count = 0;
    bool exec_checkin_factory_bound = false;
    uint64_t request_process_identity = 0;
    uint64_t request_attempt = 0;
    uint32_t request_architecture = 0;
    int32_t request_pid = 0;
    int32_t request_tid = 0;
    int32_t credential_pid = 0;
    uint32_t credential_uid = 0;
    uint32_t credential_gid = 0;
    uint32_t replacement_capture_count = 0;
    bool active_call_matches_request = false;
    bool current_selection_observed = false;
    bool capture_unpublished = false;
    bool supplied_domain_matches_selected = false;
    uint64_t image_sequence = 0;
    uint64_t exec_sequence = 0;
    bool domain_idle_before = false;
    bool seal_attempted = false;
    bool seal_succeeded = false;
    Admission admission_observed = Admission::None;
    bool completed = false;
    // Observed while the real refused result still retains the submitted work.
    // These are not inferred from the earlier pre-submission observation.
    bool current_after_refusal = false;
    bool unpublished_after_refusal = false;
    uint32_t sent_exec_checkin_replies = 0;
    int32_t reply_code = 0;
    bool reply_destination_matched = false;
    uint32_t startup_bind_count = 0;
    uint32_t startup_admit_count = 0;
    uint32_t startup_confirm_count = 0;
    uint32_t exec_complete_count = 0;
    bool weak_process_expired = false;
    bool weak_thread_expired = false;
    bool weak_attempt_expired = false;
    bool weak_domain_expired = false;
};

// Arm once at the real guest PRE barrier, before releasing it to checkout and
// native exec. No strong Process, Thread, attempt or domain owner is retained.
bool arm(Mode mode, const std::shared_ptr<DarlingServer::Process>& process,
    const std::shared_ptr<DarlingServer::Thread>& thread, int nativePid) noexcept;
Snapshot snapshot() noexcept;
// False until the exact attempt/domain were observed and all four weak owners
// expire. The caller separately verifies waitpid and registry retirement.
bool ownersExpired() noexcept;

enum class ReturnRpc : uint32_t { Checkout, Bind, Cancel, Checkin, Admit, Confirm, Complete, Count };
struct RpcSnapshot {
    uint32_t requests = 0, sent_replies = 0;
    int32_t reply_code = 0;
    bool authenticated = false, destination_matched = false;
};
struct ReturningAttempt {
    uint64_t attempt = 0, image_sequence_at_bind = 0, exec_sequence_at_bind = 0;
    bool pending_selected_observed = false, credential_plan_observed = false, startup_bound_observed = false;
    uint64_t source_device = 0, source_inode = 0, source_size = 0;
    std::array<uint8_t, 32> source_digest{};
    bool weak_attempt_expired = false, weak_domain_expired = false;
    std::array<RpcSnapshot, static_cast<std::size_t>(ReturnRpc::Count)> rpc{};
};
struct ReturningCheckpoint {
    bool idle_predecessor = false, same_process_thread = false, memory_owner_same = false;
    bool memory_identity_same = false, committed_credentials_same = false, groups_same = false;
    bool signing_same = false, accepted_signing_same = false, process_thread_alive = false;
    bool weak_attempt_expired = false, weak_domain_expired = false;
    uint64_t image_sequence = 0, last_exec_attempt = 0;
};
struct ReturningSubmission {
    uint64_t attempt = 0, image_sequence = 0, exec_sequence = 0;
    uint32_t capture_count = 0;
    bool active_call_matches_request = false, current_selection_observed = false, capture_unpublished = false;
    bool supplied_domain_matches_selected = false, domain_idle_before = false;
    Admission admission_observed = Admission::None;
    bool completed = false, seal_attempted = false;
    bool pre_completion_credentials_same = false;
};
struct ReturningSnapshot {
    bool armed = false, failed = false;
    // Live control-stage field; final checkpoint preserves its own observation.
    bool process_thread_alive = false;
    uint32_t failure = 0;
    uint64_t process_identity = 0, thread_identity = 0;
    int32_t native_pid = 0, request_pid = 0, request_tid = 0, credential_pid = 0;
    uint32_t request_architecture = 0, credential_uid = 0, credential_gid = 0;
    uint32_t bind_gate_count = 0, bind_sent_stage_count = 0, cancelled_stage_count = 0;
    bool retry_released = false;
    ReturningAttempt attempt_a, attempt_b;
    ReturningCheckpoint checkpoint;
    ReturningSubmission replacement_submission;
};
enum class ReturnStage { Bind, BindSent, Cancelled };
using ReturnStageCallback = bool (*)(ReturnStage, const ReturningSnapshot&) noexcept;

// Distinct fixture-only mode. Its one gate runs before pushCallReply takes
// the Thread lock while the child awaits Bind; no guest RPC progress is needed.
bool armReturning(const std::shared_ptr<DarlingServer::Process>& process,
    const std::shared_ptr<DarlingServer::Thread>& thread, int nativePid, ReturnStageCallback callback,
    const dserver_process_info& initial, bool tainted) noexcept;
ReturningSnapshot returningSnapshot() noexcept;
// The existing native fixture loop calls this outside sender/queue locks.
// After actual A Bind acceptance it delivers BindSent once with a fresh live
// snapshot. No work pending is success; an observer or callback failure is not.
bool dispatchReturningStages() noexcept;
bool sameCommittedIDs(const dserver_process_info& current, const dserver_process_info& prior) noexcept;
bool sameGroups(const dserver_process_info& current, const dserver_process_info& prior) noexcept;
// The caller supplies its held guest checkpoint comparison. This function
// additionally requires exact sent cancellation and weak A retirement while
// Process/Thread are alive, then gates the independent retry authorization.
bool returningCheckpoint(ReturningCheckpoint checkpoint) noexcept;
bool returningOwnersExpired() noexcept;

} // namespace NativeSubmissionObserver

#endif
