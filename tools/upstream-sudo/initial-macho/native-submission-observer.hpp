// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_INITIAL_NATIVE_SUBMISSION_OBSERVER_HPP
#define DARLING_INITIAL_NATIVE_SUBMISSION_OBSERVER_HPP

#include <cstdint>
#include <memory>

namespace DarlingServer { class Process; class Thread; }

namespace NativeSubmissionObserver {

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

} // namespace NativeSubmissionObserver

#endif
