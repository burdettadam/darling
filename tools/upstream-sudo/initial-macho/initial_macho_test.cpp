// First Mach-O launch by the original selected-startup child. This fixture uses
// the production Server and mldr. The optional stream profile adds only
// startup-owned pipes. The separate regular-read profile retains the initial
// image's memory owner and joins selected regular-file reads to those streams.
// Explicit ordinary-replacement cases reuse those streams as live-image
// barriers; the closed-stderr case closes only that slot before replacement.
// The optional context control retains only this fixture's Task/Thread owners
// and observes its current replacement after releasing those own references.
// Exact predecessor deallocations are observed by a fixture-only forwarding
// allocator wrapper, separately from reference release and work retirement.
// A separately selected inverse case holds the predecessor across normal guest
// exit, then observes current native free, old native free and C++ weak expiry.
// The original initial-only cases retain their independent checks.
#include <darlingserver/server.hpp>
#include <darlingserver/process.hpp>
#include <darlingserver/thread.hpp>
#include <darlingserver/registry.hpp>
#include <darlingserver/startup-composefs-coordinator.hpp>
#include <darlingserver/startup-filesystem.hpp>
#include <darlingserver/system-config.hpp>
#include <darlingserver/config.hpp>
#include <darlingserver/retained-image-memory.hpp>
#include <darlingserver/supervisor-channel.hpp>
#include <darlingserver/duct-tape.h>
extern "C" {
#include <darlingserver/duct-tape/hooks.internal.h>
}
#include "retained-image-memory-fixture.hpp"
#include "initial_image.h"
extern "C" {
#include "image_protection.h"
}
#include "../../../src/startup/supervisor-initial-image.hpp"
#include "native-deallocation-observer.hpp"
#include "native-submission-observer.hpp"
#include <kern/cs_blobs.h>
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <exception>
#include <fcntl.h>
#include <grp.h>
#include <iterator>
#include <linux/capability.h>
#include <linux/magic.h>
#include <memory>
#include <openssl/sha.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdexcept>
#include <string>
#include <sys/fsuid.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <utility>
#include <vector>

using namespace DarlingServer;
using namespace DarlingServer::Filesystem;

namespace {
std::atomic<unsigned> checks{0};
constexpr const char* payload = "/opt/initial-macho";
constexpr const char* streamInput = "Darling startup input\n";
constexpr const char* streamError = "MACH_STARTUP_STDERR\n";
constexpr const char parserInput[] = "@include /etc/parser-check\n"
    "@includedir /etc/parser.d\n"
    "@include parser-local\n"
    "root ALL=(ALL) /usr/bin/true\n"
    "BUILDERS ALL=(RUN_TARGET) CHECK_ID\n";
constexpr const char invalidParserInput[] = "root ALL=(ALL\n";
constexpr const char parserError[] = "stdin:1:14: syntax error\nroot ALL=(ALL\n             ^\n";
constexpr const char parserOutput[] = "stdin: parsed OK\n/etc/parser-check: parsed OK\n"
    "/etc/parser.d/commands: parsed OK\nparser-local: parsed OK\n";
constexpr const char* userExecPre = "MACH_USER_EXEC_PRE uid=503 gid=504 groups=0 tainted=1 input=1\n";
constexpr const char* versionExecPre = "MACH_USER_EXEC_PRE uid=503 gid=504 groups=0 tainted=1 input=1 metadata=1 denied=1 library=1 startup_images=5 non_setid=1 policy_bundle=1 pam_service=1 stat_abis=2 hardlinks=1\n";
constexpr const char* versionError = "sudo: /usr/bin/sudo must be owned by uid 0 and have the setuid bit set\n";
constexpr const char* parserExecPre = "MACH_USER_EXEC_PRE uid=503 gid=504 groups=0 tainted=1 input=1 metadata=1 denied=1 library=1 startup_images=5\n";
constexpr const char* userExecPost = "MACH_USER_EXEC_POST same_pid=1 argv=1 environment=1 uid=503 gid=504 groups=0 tainted=1\n";
constexpr const char* ordinaryExecPre = "MACH_ORDINARY_EXEC_PRE ids=1 taint_clear=1 input=1\n";
constexpr const char* ordinaryExecReturn = "MACH_ORDINARY_EXEC_RETURN errno=E2BIG same_pid=1 ids=1 taint_clear=1 streams=1\n";
constexpr const char* ordinaryExecPost = "MACH_ORDINARY_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 taint_clear=1\n";
constexpr const char* ordinaryExecPostClosedStderr = "MACH_ORDINARY_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 taint_clear=1 stderr_closed=1\n";
constexpr const char* ordinaryExecDone = "MACH_ORDINARY_EXEC_DONE stdin_eof=1\n";
void require(bool value, const char* label) {
    if (!value) throw std::runtime_error(label);
    ++checks;
}
void okay(int value, const char* label) {
    if (value) throw std::runtime_error(std::string(label) + ": " + std::to_string(value));
    ++checks;
}

template<class Operation>
void withOwnedCurrentContext(const std::shared_ptr<Process>& process,
        const std::shared_ptr<Thread>& guest, const Operation& operation) {
    auto kernel = Thread::currentThread();
    require(kernel && kernel != guest && !kernel->impersonatingThread(),
        "owned context control starts on its unborrowed kernel microthread");
    auto* kernelTask = dtape_hooks->current_task();
    auto* kernelThread = dtape_hooks->current_thread();
    require(kernelTask && kernelThread, "kernel lane has its own current Task and Thread");
    std::exception_ptr failure;
    const int result = kernel->withImpersonation(guest, [&] {
        try {
            auto* task = dtape_hooks->current_task();
            auto* thread = dtape_hooks->current_thread();
            require(Thread::currentThread() == kernel && kernel->impersonatingThread() == guest &&
                task && thread && dtape_thread_context(thread) == guest.get(),
                "production current hooks resolve the exact admitted guest Thread and Task");
            auto processEntry = processRegistry().lookupEntryByID(process->id());
            auto threadEntry = threadRegistry().lookupEntryByID(guest->id());
            require(processEntry && *processEntry == process &&
                threadEntry && *threadEntry == guest && guest->process() == process &&
                !process->isDead() && !guest->isDead(),
                "owned current context retains its exact live registered Process and Thread");
            require(!process->tracerProcess(),
                "owned untraced guest keeps its ordinary tracer disposition");
            operation(task, thread);
        } catch (...) {
            failure = std::current_exception();
            throw;
        }
    });
    if (failure) std::rethrow_exception(failure);
    okay(result, "owned guest impersonation completes");
    require(Thread::currentThread() == kernel && !kernel->impersonatingThread() &&
        dtape_hooks->current_task() == kernelTask && dtape_hooks->current_thread() == kernelThread,
        "completed impersonation restores the kernel current context");
}

// The guest waits at E and X while its native controller uses the existing
// admitted impersonation path. No hooks are replaced and no observer reset is
// requested. Exact predecessor deallocations have their own observations;
// reference release alone does not prove either destruction or work retirement.
class OwnedContextLifecycle {
    using AllocationSlot = NativeDeallocationObserver::Slot;
    struct Owners {
        std::shared_ptr<Process> process;
        std::shared_ptr<Thread> thread;
        dtape_task_t* predecessorTask = nullptr;
        dtape_thread_t* predecessorThread = nullptr;
        dtape_task_t* replacementTask = nullptr;
        dtape_thread_t* replacementThread = nullptr;
        unsigned taskReleases = 0, threadReleases = 0;
        bool retainedNegativeObserved = false;

        void release(dtape_task_t*& task, dtape_thread_t*& thread) noexcept {
            // Clear ownership before a release that may dispose its object.
            // No caller reads or compares either released pointer afterward.
            if (auto* owned = std::exchange(thread, nullptr)) {
                dtape_thread_release(owned);
                ++threadReleases;
            }
            if (auto* owned = std::exchange(task, nullptr)) {
                dtape_task_release(owned);
                ++taskReleases;
            }
        }
        void releaseAll() noexcept {
            release(predecessorTask, predecessorThread);
            release(replacementTask, replacementThread);
        }
        bool empty() const noexcept {
            return !predecessorTask && !predecessorThread && !replacementTask && !replacementThread;
        }
    };

    std::shared_ptr<Owners> owners_;
    std::unique_ptr<PreparedKernelWork> cleanup_;
    bool predecessorObserved_ = false, completed_ = false;
    bool retainedNegativeObserved_ = false, destructionObserved_ = false;
    bool destructionBeforeResume_ = false;

    template<class Operation>
    static void withCurrent(const std::shared_ptr<Owners>& owners, const Operation& operation) {
        withOwnedCurrentContext(owners->process, owners->thread, operation);
    }

public:
    OwnedContextLifecycle(const std::shared_ptr<Process>& process, const std::shared_ptr<Thread>& thread):
        owners_(std::make_shared<Owners>()) {
        owners_->process = process;
        owners_->thread = thread;
        // Prepare a nonallocating failure-cleanup submission before the first
        // retain. Its heap owner keeps C++ contexts alive through that release.
        cleanup_ = Thread::prepareKernelCleanup([owners = owners_]() noexcept { owners->releaseAll(); });
    }
    OwnedContextLifecycle(const OwnedContextLifecycle&) = delete;
    OwnedContextLifecycle& operator=(const OwnedContextLifecycle&) = delete;
    ~OwnedContextLifecycle() {
        if (owners_ && !owners_->empty()) Thread::postKernelCleanup(std::move(cleanup_));
    }

    void retainPredecessor() {
        require(owners_ && owners_->empty() && !predecessorObserved_, "one owned pre-exec context observation");
        std::unique_ptr<void, decltype(&std::free)> forwarding(std::calloc(1, 1), std::free);
        require(forwarding && NativeDeallocationObserver::arm(AllocationSlot::ForwardingControl, forwarding.get()),
            "allocator forwarding control owns one exact armed allocation");
        require(!NativeDeallocationObserver::completed(AllocationSlot::ForwardingControl),
            "allocator forwarding control is not complete before free");
        forwarding.reset();
        require(NativeDeallocationObserver::completed(AllocationSlot::ForwardingControl),
            "active allocator wrapper observes the completed real free");
        Thread::kernelSync([owners = owners_] {
            withCurrent(owners, [&](dtape_task_t* task, dtape_thread_t* thread) {
                dtape_task_retain(task);
                owners->predecessorTask = task;
                dtape_thread_retain(thread);
                owners->predecessorThread = thread;
                require(NativeDeallocationObserver::arm(AllocationSlot::PredecessorTask, task) &&
                    NativeDeallocationObserver::arm(AllocationSlot::PredecessorThread, thread),
                    "exact predecessor allocations are armed while native retains prevent destruction");
            });
        });
        predecessorObserved_ = true;
    }

    void observeReplacementAndRelease() {
        require(owners_ && predecessorObserved_ && owners_->predecessorTask && owners_->predecessorThread &&
            !owners_->replacementTask && !owners_->replacementThread && !completed_,
            "one owned post-exec observation follows its retained predecessor");
        Thread::kernelSync([owners = owners_] {
            withCurrent(owners, [&](dtape_task_t* task, dtape_thread_t* thread) {
                require(task != owners->predecessorTask && thread != owners->predecessorThread,
                    "completed selected exec has distinct current Task and Thread owners");
                dtape_task_retain(task);
                owners->replacementTask = task;
                dtape_thread_retain(thread);
                owners->replacementThread = thread;
            });
            require(!NativeDeallocationObserver::completed(AllocationSlot::PredecessorTask) &&
                !NativeDeallocationObserver::completed(AllocationSlot::PredecessorThread),
                "retained predecessor Task and Thread have not been freed at the replacement barrier");
            owners->retainedNegativeObserved = true;
            // Outside impersonation and native locks, retire exactly our old
            // Thread retain before our old Task retain on this kernel lane.
            owners->release(owners->predecessorTask, owners->predecessorThread);
            withCurrent(owners, [&](dtape_task_t* task, dtape_thread_t* thread) {
                require(task == owners->replacementTask && thread == owners->replacementThread,
                    "exact replacement current contexts survive our predecessor reference releases");
            });
            owners->release(owners->replacementTask, owners->replacementThread);
            // Read only the current hooks anew; all saved raw owners are empty.
            withCurrent(owners, [](dtape_task_t*, dtape_thread_t*) {});
        });
        require(owners_->empty() && owners_->taskReleases == 2 && owners_->threadReleases == 2,
            "all four fixture-owned Task and Thread reference releases completed before guest continuation");
        completed_ = true;
        retainedNegativeObserved_ = owners_->retainedNegativeObserved;
        // The receipt records the first observation phase for both completed
        // frees. A later phase does not assert when the deallocations occurred.
        destructionObserved_ = NativeDeallocationObserver::completed(AllocationSlot::PredecessorTask) &&
            NativeDeallocationObserver::completed(AllocationSlot::PredecessorThread);
        destructionBeforeResume_ = destructionObserved_;
        cleanup_.reset();
        owners_.reset();
    }

    bool completed() const noexcept { return completed_; }

    bool observeDestructionAfterExit() noexcept {
        destructionObserved_ = destructionObserved_ ||
            (NativeDeallocationObserver::completed(AllocationSlot::PredecessorTask) &&
             NativeDeallocationObserver::completed(AllocationSlot::PredecessorThread));
        return destructionObserved_;
    }
    std::string destructionReceipt() const {
        require(completed_ && retainedNegativeObserved_ && destructionObserved_,
            "native destruction receipt requires both exact completed allocator observations");
        return std::string(",\"native_destruction\":{\"format\":1,"
            "\"scope\":\"exact-predecessor-native-allocations\","
            "\"mechanism\":\"forwarded-free-return\",\"forwarding_control\":true,"
            "\"retained_negative_control\":true,\"task_freed\":true,\"thread_freed\":true,"
            "\"phase\":\"") + (destructionBeforeResume_ ? "before-guest-resume" : "after-guest-exit") + "\"}";
    }
};

// Inverse lifetime control: no stored or queued fixture owner may keep the C++
// Process/Thread alive across X. Native references are the only owned objects;
// weak observations must never be locked after the guest is allowed to exit.
class OwnedContextInverseLifetime {
    using AllocationSlot = NativeDeallocationObserver::Slot;
    struct NativeReferences {
        dtape_task_t* predecessorTask = nullptr;
        dtape_thread_t* predecessorThread = nullptr;
        dtape_task_t* replacementTask = nullptr;
        dtape_thread_t* replacementThread = nullptr;
        unsigned taskReleases = 0, threadReleases = 0;

        void release(dtape_task_t*& task, dtape_thread_t*& thread) noexcept {
            // Consume each owned reference before native disposal. Released
            // pointers are never read or compared by the fixture afterward.
            if (auto* owned = std::exchange(thread, nullptr)) {
                dtape_thread_release(owned);
                ++threadReleases;
            }
            if (auto* owned = std::exchange(task, nullptr)) {
                dtape_task_release(owned);
                ++taskReleases;
            }
        }
        void releaseAll() noexcept {
            release(replacementTask, replacementThread);
            release(predecessorTask, predecessorThread);
        }
        bool empty() const noexcept {
            return !predecessorTask && !predecessorThread && !replacementTask && !replacementThread;
        }
    };

    std::weak_ptr<Process> process_;
    std::weak_ptr<Thread> thread_;
    std::shared_ptr<NativeReferences> references_ = std::make_shared<NativeReferences>();
    std::unique_ptr<PreparedKernelWork> cleanup_;
    bool predecessorObserved_ = false, replacementObserved_ = false;
    bool contextOwnersReleased_ = false, completed_ = false;

public:
    OwnedContextInverseLifetime(const std::shared_ptr<Process>& process, const std::shared_ptr<Thread>& thread):
        process_(process), thread_(thread) {
        // Prepared failure cleanup captures only native references, never a
        // Process/Thread shared_ptr or this observer's address.
        cleanup_ = Thread::prepareKernelCleanup([references = references_]() noexcept { references->releaseAll(); });
    }
    OwnedContextInverseLifetime(const OwnedContextInverseLifetime&) = delete;
    OwnedContextInverseLifetime& operator=(const OwnedContextInverseLifetime&) = delete;
    ~OwnedContextInverseLifetime() {
        if (references_ && !references_->empty()) Thread::postKernelCleanup(std::move(cleanup_));
    }

    void retainPredecessor() {
        require(references_->empty() && !predecessorObserved_, "one inverse pre-exec context observation");
        std::unique_ptr<void, decltype(&std::free)> forwarding(std::calloc(1, 1), std::free);
        require(forwarding && NativeDeallocationObserver::arm(AllocationSlot::ForwardingControl, forwarding.get()),
            "inverse allocator control owns one exact armed allocation");
        require(!NativeDeallocationObserver::completed(AllocationSlot::ForwardingControl),
            "inverse allocator control remains incomplete before free");
        forwarding.reset();
        require(NativeDeallocationObserver::completed(AllocationSlot::ForwardingControl),
            "inverse active forwarding control observes the completed real free");
        Thread::kernelSync([weakProcess = process_, weakThread = thread_, references = references_] {
            // These strong owners are callback locals. Queued callable storage
            // retains only the weak contexts and native reference holder.
            auto process = weakProcess.lock();
            auto thread = weakThread.lock();
            require(process && thread, "inverse initial C++ contexts are live before guest release");
            withOwnedCurrentContext(process, thread, [&](dtape_task_t* task, dtape_thread_t* nativeThread) {
                dtape_task_retain(task);
                references->predecessorTask = task;
                dtape_thread_retain(nativeThread);
                references->predecessorThread = nativeThread;
                require(NativeDeallocationObserver::arm(AllocationSlot::PredecessorTask, task) &&
                    NativeDeallocationObserver::arm(AllocationSlot::PredecessorThread, nativeThread),
                    "inverse predecessor allocation slots are armed under owned native retains");
            });
        });
        predecessorObserved_ = true;
    }

    void observeReplacementAndReleaseCurrent() {
        require(predecessorObserved_ && !replacementObserved_ && references_->predecessorTask &&
            references_->predecessorThread && !references_->replacementTask && !references_->replacementThread,
            "one inverse replacement observation follows its retained predecessor");
        Thread::kernelSync([weakProcess = process_, weakThread = thread_, references = references_] {
            auto process = weakProcess.lock();
            auto thread = weakThread.lock();
            require(process && thread, "inverse replacement C++ contexts are live at the held barrier");
            withOwnedCurrentContext(process, thread, [&](dtape_task_t* task, dtape_thread_t* nativeThread) {
                require(task != references->predecessorTask && nativeThread != references->predecessorThread,
                    "inverse replacement owns a distinct exact native Task and Thread");
                dtape_task_retain(task);
                references->replacementTask = task;
                dtape_thread_retain(nativeThread);
                references->replacementThread = nativeThread;
                require(NativeDeallocationObserver::arm(AllocationSlot::CurrentTask, task) &&
                    NativeDeallocationObserver::arm(AllocationSlot::CurrentThread, nativeThread),
                    "inverse current allocation slots are armed under owned native retains");
            });
            require(!NativeDeallocationObserver::completed(AllocationSlot::PredecessorTask) &&
                !NativeDeallocationObserver::completed(AllocationSlot::PredecessorThread),
                "inverse predecessor remains unfreed at the replacement barrier");
            references->release(references->replacementTask, references->replacementThread);
            withOwnedCurrentContext(process, thread, [](dtape_task_t*, dtape_thread_t*) {});
            require(!NativeDeallocationObserver::completed(AllocationSlot::CurrentTask) &&
                !NativeDeallocationObserver::completed(AllocationSlot::CurrentThread),
                "inverse current native objects remain live after only the fixture references are released");
        });
        require(!references_->replacementTask && !references_->replacementThread &&
            references_->taskReleases == 1 && references_->threadReleases == 1,
            "inverse replacement fixture native references are both released before X");
        replacementObserved_ = true;
    }

    void releaseFixtureContextOwners(std::shared_ptr<Process>& process, std::shared_ptr<Thread>& thread) {
        require(replacementObserved_ && !contextOwnersReleased_ && process && thread &&
            !process_.owner_before(process) && !process.owner_before(process_) &&
            !thread_.owner_before(thread) && !thread.owner_before(thread_),
            "inverse fixture drops exactly the previously observed C++ context owners");
        thread.reset();
        process.reset();
        contextOwnersReleased_ = true;
    }

    bool readyForGuestExit() const noexcept { return contextOwnersReleased_; }

    void completeAfterGuestExit(pid_t childPid, std::chrono::steady_clock::time_point deadline) {
        require(contextOwnersReleased_ && !completed_, "inverse finalization follows fixture owner release and guest exit");
        while (!NativeDeallocationObserver::completed(AllocationSlot::CurrentTask) ||
                !NativeDeallocationObserver::completed(AllocationSlot::CurrentThread)) {
            require(std::chrono::steady_clock::now() < deadline,
                "inverse exact current Task and Thread frees complete within the existing retirement bound");
            std::this_thread::yield();
        }
        require(!processRegistry().lookupEntryByID(childPid) && !threadRegistry().lookupEntryByID(childPid),
            "inverse registries are retired after both current frees and before predecessor release");
        require(references_->predecessorTask && references_->predecessorThread &&
            !NativeDeallocationObserver::completed(AllocationSlot::PredecessorTask) &&
            !NativeDeallocationObserver::completed(AllocationSlot::PredecessorThread),
            "retained predecessor allocations remain unfreed after both current frees");
        require(!process_.expired() && !thread_.expired(),
            "production predecessor native pins preserve both C++ contexts after current free without fixture owners");
        Thread::kernelSync([references = references_] {
            auto kernel = Thread::currentThread();
            require(kernel && !kernel->impersonatingThread(),
                "inverse predecessor release uses the existing unborrowed kernel lane");
            // No guest lookup, impersonation or current-hook query after exit.
            references->release(references->predecessorTask, references->predecessorThread);
        });
        require(references_->empty() && references_->taskReleases == 2 && references_->threadReleases == 2,
            "inverse fixture released exactly its two Task and two Thread references");
        while (!NativeDeallocationObserver::completed(AllocationSlot::PredecessorTask) ||
                !NativeDeallocationObserver::completed(AllocationSlot::PredecessorThread) ||
                !process_.expired() || !thread_.expired()) {
            require(std::chrono::steady_clock::now() < deadline,
                "inverse old native frees and separate C++ weak expirations complete within the existing retirement bound");
            std::this_thread::yield();
        }
        completed_ = true;
        cleanup_.reset();
        references_.reset();
    }

    std::string receipt(const RetainedImageMemoryFixture::SelectedExecObservation& selected) const {
        require(completed_, "inverse receipt requires current free, retained predecessor controls and final weak expiry");
        // Phases name the first combined observation of each pair, without a
        // Task-versus-Thread order and without claiming all old work retired.
        return ",\"ordinary_inverse_lifetime\":{\"format\":1,"
            "\"scope\":\"current-native-free-before-retained-predecessor-release\","
            "\"native_process\":" + std::to_string(selected.memory.binding.nativeProcess) +
            ",\"process_identity\":" + std::to_string(selected.memory.binding.processIdentity) +
            ",\"attempt\":" + std::to_string(selected.lastExecAttempt) +
            ",\"image_sequence\":" + std::to_string(selected.memory.binding.imageSequence) +
            ",\"forwarding_control\":true,\"predecessor_current_observed\":true,\"predecessor_refs_retained\":true,"
            "\"replacement_current_observed\":true,\"distinct_task_thread\":true,\"replacement_refs_released\":true,"
            "\"fixture_context_owners_released\":true,\"current_task_freed\":true,\"current_thread_freed\":true,"
            "\"current_free_phase\":\"after-guest-exit\",\"registries_retired_before_predecessor_release\":true,"
            "\"predecessor_retained_negative\":true,\"process_alive_while_predecessor_retained\":true,"
            "\"thread_alive_while_predecessor_retained\":true,\"predecessor_refs_released\":true,"
            "\"own_task_refs_released\":2,\"own_thread_refs_released\":2,\"predecessor_task_freed\":true,"
            "\"predecessor_thread_freed\":true,\"predecessor_free_phase\":\"after-current-free\","
            "\"cpp_process_expired\":true,\"cpp_thread_expired\":true,\"all_old_work_retired\":false,"
            "\"mach_observer_retirement_qualified\":false,\"observer_reset_qualified\":false}";
    }
};

std::vector<int> numbers(const char* path, bool descriptors = false) {
    DIR* directory = opendir(path);
    require(directory, "open exact native inventory");
    const int own = dirfd(directory);
    std::vector<int> result;
    while (true) {
        errno = 0;
        dirent* entry = readdir(directory);
        if (!entry) { const int error = errno; closedir(directory); require(!error, "complete inventory"); break; }
        if (entry->d_name[0] == '.') continue;
        char* end = nullptr;
        long value = strtol(entry->d_name, &end, 10);
        require(end && !*end && value >= 0 && value <= INT32_MAX, "bounded inventory member");
        if (!descriptors || value != own) result.push_back(static_cast<int>(value));
    }
    std::sort(result.begin(), result.end());
    return result;
}
std::vector<int> descriptors() { return numbers("/proc/self/fd", true); }
std::vector<int> added(const std::vector<int>& after, const std::vector<int>& before) {
    std::vector<int> result;
    std::set_difference(after.begin(), after.end(), before.begin(), before.end(), std::back_inserter(result));
    return result;
}
std::string jsonNumbers(const std::vector<int>& values) {
    std::string result = "[";
    for (int value : values) { if (result.size() > 1) result += ','; result += std::to_string(value); }
    return result + ']';
}
std::string descriptorTarget(int descriptor) {
    char target[128];
    auto path = "/proc/self/fd/" + std::to_string(descriptor);
    ssize_t length = readlink(path.c_str(), target, sizeof(target));
    require(length > 0 && length < static_cast<ssize_t>(sizeof(target)), "bounded descriptor target");
    return std::string(target, static_cast<size_t>(length));
}
DeclarationGeneration digest(const char* text) {
    DeclarationGeneration result{};
    require(strlen(text) == result.size() * 2, "exact digest length");
    auto digit = [](char value) { return value >= '0' && value <= '9' ? value - '0' :
        value >= 'a' && value <= 'f' ? value - 'a' + 10 : -1; };
    for (size_t index = 0; index < result.size(); ++index) {
        int high = digit(text[index * 2]), low = digit(text[index * 2 + 1]);
        require(high >= 0 && low >= 0, "canonical source digest");
        result[index] = static_cast<uint8_t>((high << 4) | low);
    }
    return result;
}
void expectByte(int descriptor, char expected, int timeout = 45000) {
    using namespace std::chrono;
    const auto deadline = steady_clock::now() + milliseconds(timeout);
    // An interrupted read must recheck readiness within the original wait.
    for (;;) {
        pollfd pending{descriptor, POLLIN, 0};
        const auto remaining = ceil<milliseconds>(deadline - steady_clock::now()).count();
        const int ready = remaining > 0 ? poll(&pending, 1, static_cast<int>(remaining)) : 0;
        if (ready < 0 && errno == EINTR) continue;
        require(ready == 1 && (pending.revents & POLLIN), "bounded startup phase wait");
        char value = 0;
        const ssize_t count = read(descriptor, &value, 1);
        if (count < 0 && errno == EINTR) continue;
        require(count == 1 && value == expected, "exact startup phase");
        return;
    }
}
void writeAll(int descriptor, const char* bytes, size_t length) {
    while (length) {
        const ssize_t count = write(descriptor, bytes, length);
        if (count < 0 && errno == EINTR) continue;
        require(count > 0, "complete bounded stream write");
        bytes += count; length -= static_cast<size_t>(count);
    }
}
std::string streamDigest(const std::string& bytes) {
    unsigned char digest[SHA256_DIGEST_LENGTH];
    require(SHA256(reinterpret_cast<const unsigned char*>(bytes.data()), bytes.size(), digest),
        "hash observed stream bytes");
    constexpr char digits[] = "0123456789abcdef";
    std::string result;
    for (unsigned char value : digest) { result += digits[value >> 4]; result += digits[value & 15]; }
    return result;
}
std::vector<int> pipeInventory(const std::vector<int>& created, const StartupPipePeers& peers) {
    require(created.size() == 6, "three stream peers and three identity pins");
    std::vector<int> result{peers.input.fd(), peers.output.fd(), peers.error.fd()};
    for (int peer : {peers.input.fd(), peers.output.fd(), peers.error.fd()}) {
        struct stat endpoint{};
        require(peer > 2 && fstat(peer, &endpoint) == 0 && S_ISFIFO(endpoint.st_mode), "native stream peer");
        int matched = -1;
        for (int descriptor : created) {
            const int flags = fcntl(descriptor, F_GETFL);
            if (flags < 0 || !(flags & O_PATH)) continue;
            struct stat identity{};
            require(fstat(descriptor, &identity) == 0, "observe retained pipe identity");
            if (identity.st_dev == endpoint.st_dev && identity.st_ino == endpoint.st_ino) {
                require(matched < 0, "exactly one pin per startup stream"); matched = descriptor;
            }
        }
        require(matched > 2, "startup pipe retains an identity-only pin"); result.push_back(matched);
    }
    auto ordered = result; std::sort(ordered.begin(), ordered.end());
    require(ordered == created && std::adjacent_find(ordered.begin(), ordered.end()) == ordered.end(),
        "complete disjoint startup stream inventory");
    return result;
}
enum class StreamOutcome {
    InitialRejected,
    GuestCompleted,
    OrdinaryVersionDenied,
    InvalidPolicyRejected,
    ReplacementCaptureRefused,
};
struct StreamCapture {
    StartupPipePeers peers;
    std::string output, error;
    bool outputEof = false, errorEof = false;

    explicit StreamCapture(StartupPipePeers&& owned) : peers(std::move(owned)) {}
    void drain(FD& descriptor, std::string& bytes, bool& eof, int forward) {
        if (eof) return;
        char buffer[1024];
        while (true) {
            const ssize_t count = read(descriptor.fd(), buffer, sizeof(buffer));
            if (count < 0 && errno == EINTR) continue;
            if (count < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) return;
            require(count >= 0, "read owned startup stream peer");
            if (!count) { eof = true; descriptor = FD(); return; }
            require(bytes.size() + static_cast<size_t>(count) <= 16 * 1024, "bounded guest stream output");
            bytes.append(buffer, static_cast<size_t>(count));
            writeAll(forward, buffer, static_cast<size_t>(count));
        }
    }
    void drain() {
        drain(peers.output, output, outputEof, STDOUT_FILENO);
        drain(peers.error, error, errorEof, STDERR_FILENO);
    }
    std::string receipt(StreamOutcome outcome) const {
        require(outputEof && errorEof && peers.input.fd() < 0, "all startup channel endpoints have retired");
        switch (outcome) {
            case StreamOutcome::InitialRejected:
                require(output.empty(), "initial rejection has no guest stream output");
                break;
            case StreamOutcome::InvalidPolicyRejected:
                require(output == parserExecPre && error == std::string(streamError) + parserError,
                    "visudo rejected the malformed rule at the expected position");
                break;
            case StreamOutcome::OrdinaryVersionDenied:
                require(output == versionExecPre && error == std::string(streamError) + versionError,
                    "only the ordinary caller marker and expected upstream refusal were emitted");
                break;
            case StreamOutcome::GuestCompleted:
                require(error == streamError, "completed guest has exact startup stderr");
                break;
            case StreamOutcome::ReplacementCaptureRefused:
                require(output == ordinaryExecPre &&
                    error == std::string(streamError) + "Failed to checkin with darlingserver\n",
                    "refused replacement has only its pre-exec marker and terminal loader diagnostic");
                break;
        }
        return ",\"startup_streams\":{\"stdin_payload_sent\":true,\"stdin_peer_closed\":true,"
            "\"stdout_eof\":true,\"stderr_eof\":true,\"stdout_bytes\":" + std::to_string(output.size()) +
            ",\"stderr_bytes\":" + std::to_string(error.size()) + ",\"stdout_sha256\":\"" + streamDigest(output) +
            "\",\"stderr_sha256\":\"" + streamDigest(error) + "\",\"guest_contract_completed\":" +
            (outcome == StreamOutcome::GuestCompleted ? "true}" : "false}");
    }
};
void requireOrdinaryCredentials(const RetainedImageMemoryFixture::SelectedExecObservation& observed, bool userExec = false) {
    const auto& ids = observed.credentials;
    if (userExec) {
        require(ids.eternal_id == observed.memory.binding.processIdentity &&
            ids.real_uid == 503 && ids.effective_uid == 503 && ids.saved_uid == 503 &&
            ids.real_gid == 504 && ids.effective_gid == 504 && ids.saved_gid == 504 &&
            observed.tainted && !ids.group_count,
            "ordinary user replacement requires all six dropped IDs, empty groups and sticky taint");
        return;
    }
    require(ids.eternal_id == observed.memory.binding.processIdentity &&
        !ids.real_uid && !ids.effective_uid && !ids.saved_uid &&
        !ids.real_gid && !ids.effective_gid && !ids.saved_gid && !observed.tainted && !ids.group_count,
        "ordinary replacement preserves six guest root IDs, empty groups and clear credential taint");
}
std::string credentialReceipt(const RetainedImageMemoryFixture::SelectedExecObservation& observed) {
    const auto& ids = observed.credentials;
    std::string groups = "[";
    for (uint32_t index = 0; index < ids.group_count; ++index) {
        if (index) groups += ',';
        groups += std::to_string(ids.groups[index]);
    }
    groups += ']';
    return "{\"real_uid\":" + std::to_string(ids.real_uid) +
        ",\"effective_uid\":" + std::to_string(ids.effective_uid) +
        ",\"saved_uid\":" + std::to_string(ids.saved_uid) +
        ",\"real_gid\":" + std::to_string(ids.real_gid) +
        ",\"effective_gid\":" + std::to_string(ids.effective_gid) +
        ",\"saved_gid\":" + std::to_string(ids.saved_gid) +
        ",\"tainted\":" + (observed.tainted ? "true" : "false") +
        ",\"supplementary_groups\":" + groups + '}';
}
void ordinaryIdentity(uid_t uid, gid_t gid, bool dumpable) {
    uid_t real, effective, saved;
    gid_t groupReal, groupEffective, groupSaved, supplementary;
    require(getresuid(&real, &effective, &saved) == 0 && real == uid && effective == uid && saved == uid &&
        setfsuid(static_cast<uid_t>(-1)) == static_cast<int>(uid), "all native user IDs are ordinary");
    require(getresgid(&groupReal, &groupEffective, &groupSaved) == 0 && groupReal == gid &&
        groupEffective == gid && groupSaved == gid && setfsgid(static_cast<gid_t>(-1)) == static_cast<int>(gid) &&
        getgroups(1, &supplementary) == 1 && supplementary == gid, "all native group IDs are ordinary");
    __user_cap_header_struct header{_LINUX_CAPABILITY_VERSION_3, 0};
    __user_cap_data_struct data[2]{};
    require(syscall(SYS_capget, &header, data) == 0, "observe native capabilities");
    for (const auto& item : data) require(!item.effective && !item.permitted && !item.inheritable, "empty native capabilities");
    require(prctl(PR_GET_DUMPABLE) == (dumpable ? 1 : 0) && prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) == 1,
        "native confinement is retained");
}
StartupDirectories prefixDirectories(const char* lowerPath, const char* mountPath, uid_t uid, gid_t gid) {
    const std::string mountName(mountPath);
    require(mountName.size() > 6 && mountName.substr(mountName.size() - 6) == "/mount", "fixed prefix mount leaf");
    auto parent = mountName.substr(0, mountName.size() - 6);
    for (const char* leaf : {"upper", "work"}) {
        auto path = parent + '/' + leaf;
        require(mkdir(path.c_str(), 0700) == 0 && chown(path.c_str(), uid, gid) == 0, "fresh ordinary prefix layer");
    }
    FD lower(open(lowerPath, O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    FD upper(open((parent + "/upper").c_str(), O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    FD work(open((parent + "/work").c_str(), O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    require(lower.fd() >= 0 && upper.fd() >= 0 && work.fd() >= 0, "pin prefix inputs");
    auto options = "lowerdir=/proc/self/fd/" + std::to_string(lower.fd()) + ",upperdir=/proc/self/fd/" +
        std::to_string(upper.fd()) + ",workdir=/proc/self/fd/" + std::to_string(work.fd());
    require(mount("overlay", mountPath, "overlay", MS_NOSUID | MS_NODEV, options.c_str()) == 0, "mount writable prefix");
    FD mounted(open(mountPath, O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    struct statfs filesystem{}; struct stat state{};
    require(mounted.fd() >= 0 && fstatfs(mounted.fd(), &filesystem) == 0 && filesystem.f_type == OVERLAYFS_SUPER_MAGIC &&
        !(filesystem.f_flags & ST_RDONLY) && fstat(mounted.fd(), &state) == 0 && state.st_uid == uid &&
        state.st_gid == gid && (state.st_mode & 07777) == 0700, "actual private writable prefix");
    auto result = StartupDirectories::captureRootKernelOverlay(lower.fd(), mounted.fd());
    require(result.available() && result.state() == StartupDirectories::State::Captured, "capture actual startup directories");
    return result;
}

FD sealedImage(const char* source, const DeclarationGeneration& expected, int inheritedSnapshot = -1) {
    std::optional<SupervisorInitialImage> snapshot;
    if (inheritedSnapshot >= 0) {
        okay(SupervisorInitialImage::pin(inheritedSnapshot, expected, snapshot), "pin independently selected initial image");
    } else {
        FD input(open(source, O_RDONLY | O_NOFOLLOW | O_CLOEXEC));
        struct stat before{};
        require(input.fd() >= 0 && fstat(input.fd(), &before) == 0 && S_ISREG(before.st_mode) && before.st_uid == 0 &&
            (before.st_mode & 07777) == 0444 && before.st_size > 32 && before.st_size <= MLDR_INITIAL_IMAGE_MAX,
            "root-owned bounded initial image source");
        okay(SupervisorInitialImage::prepare(input.fd(), expected, snapshot), "own verified initial image snapshot");
    }
    require(snapshot.has_value(), "prepared initial image owner");
    // Only this test launch creates a descriptor that may cross exec.
    FD readonly(fcntl(snapshot->descriptor(), F_DUPFD_CLOEXEC, 3));
    require(readonly.fd() >= 3, "own initial image inheritance alias");
    require(fcntl(readonly.fd(), F_SETFD, 0) == 0, "transfer only owned image across first native exec");
    return readonly;
}

[[noreturn]] void child(int control, char** argv, uid_t uid, gid_t gid, bool pipeStreams,
        bool regularRead, bool directoryDescriptions, bool directoryEnumeration, bool pathQueries,
        bool ordinaryReplacement, bool closedStderr, bool returningExec, bool userExec, bool parser, bool version,
        const std::vector<int>& selectedDescriptors, int inheritedSnapshot = -1) {
    try {
        require(getpid() == 1 && getppid() == 0, "original child is PID namespace init");
        require(prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0, 0, 0) == 0 && prctl(PR_SET_KEEPCAPS, 0) == 0 &&
            setgroups(1, &gid) == 0 && setresgid(gid, gid, gid) == 0 && setresuid(uid, uid, uid) == 0,
            "permanent original-child native identity drop");
        __user_cap_header_struct header{_LINUX_CAPABILITY_VERSION_3, 0}; __user_cap_data_struct empty[2]{};
        require(syscall(SYS_capset, &header, empty) == 0 && prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == 0 &&
            prctl(PR_SET_DUMPABLE, 1) == 0 && prctl(PR_SET_PDEATHSIG, SIGKILL) == 0, "ordinary child confinement");
        ordinaryIdentity(uid, gid, true);
        auto expectedDescriptors = std::vector<int>{0, 1, 2, control};
        expectedDescriptors.insert(expectedDescriptors.end(), selectedDescriptors.begin(), selectedDescriptors.end());
        if (inheritedSnapshot >= 0) expectedDescriptors.push_back(inheritedSnapshot);
        std::sort(expectedDescriptors.begin(), expectedDescriptors.end());
        require(descriptors() == expectedDescriptors, "original child has only startup control and selected channels");
        const char ready = 'R';
        require(send(control, &ready, 1, MSG_NOSIGNAL) == 1, "announce waiting original child");
        if (pipeStreams) {
            okay(StartupComposefsChild::receivePipeStreams(control), "install explicit owned startup streams");
            require(descriptors() == expectedDescriptors, "stream installation closes temporary aliases");
        }
        expectByte(control, '.');
        if (ordinaryReplacement) expectByte(control, 'H');
        // Only the selected coordinator can release this phase. No executable
        // or runtime FD alters the independently observed startup descriptor set.
        for (int index : {2, 5, 7}) {
            errno = 0; int refused = open(argv[index], O_RDONLY | O_CLOEXEC);
            if (refused >= 0) close(refused);
            require(refused == -1 && errno == EACCES, "ordinary child cannot open selected backing path");
        }
        FD image = sealedImage(argv[16], digest(argv[17]), inheritedSnapshot);
        if (inheritedSnapshot >= 0) close(inheritedSnapshot);
        close(control);
        auto carrier = std::string("1:") + std::to_string(image.fd());
        auto socketPath = std::string(argv[12]) + "/.darlingserver.sock";
        require(clearenv() == 0 && setenv("__mldr_sockpath", socketPath.c_str(), 1) == 0 &&
            setenv("__mldr_DYLD_ROOT_PATH", argv[15], 1) == 0 &&
            setenv(MLDR_INITIAL_IMAGE_ENV_NAME, carrier.c_str(), 1) == 0,
            "only explicit first-launch loader environment");
        if (!selectedDescriptors.empty()) {
            require(selectedDescriptors.size() == 2, "exact selected child channel count");
            for (int descriptor : selectedDescriptors)
                require(fcntl(descriptor, F_SETFD, 0) == 0, "carry selected channel into Mach-O caller");
            require(setenv("DARLING_SELECTED_FORK_INITIAL_MEMORY_OWNER_FD",
                        std::to_string(selectedDescriptors[0]).c_str(), 1) == 0 &&
                    setenv("DARLING_SELECTED_FORK_REPLACEMENT_MEMORY_OWNER_FD",
                        std::to_string(selectedDescriptors[1]).c_str(), 1) == 0,
                "name selected channels for the Mach-O caller");
        }
        // The packaged ELF interpreter/RPATH point at the copied native
        // runtime. Direct exec preserves /proc/self/exe for mldr's unchanged
        // layout retry path. argv[1] is diagnostic: the sealed FD supplies it.
        execl(argv[14], argv[14],
            "/initial-policy-caller", closedStderr ? "caller-ordinary-replacement-closed-stderr" :
                returningExec ? "caller-ordinary-replacement-returning-exec" :
            version ? "caller-sudo-version" :
            parser ? "caller-visudo-parser" :
            userExec ? "caller-ordinary-user-exec" :
                ordinaryReplacement ? "caller-ordinary-replacement" :
                pathQueries ? "caller-path-queries" : directoryEnumeration ? "caller-enumeration" :
                directoryDescriptions ? "caller-directories" :
                regularRead ? "caller-files" : pipeStreams ? "caller-streams" : "caller-memory",
            static_cast<char*>(nullptr));
        throw std::runtime_error("native exec of source-bound mldr failed");
    } catch (const std::exception& error) {
        fprintf(stderr, "FAIL initial Mach-O child: %s (errno=%d)\n", error.what(), errno); _exit(1);
    }
}

std::string submissionReceipt(bool refused) {
    const auto value = NativeSubmissionObserver::snapshot();
    require(value.armed && !value.failed && !value.failure && value.process_identity && value.thread_identity &&
        value.native_pid > 0 && value.exec_checkin_count == 1 && value.exec_checkin_factory_bound &&
        value.request_process_identity == value.process_identity && value.request_attempt == 1 &&
        value.request_architecture == dserver_rpc_architecture_x86_64 && value.request_pid == 1 && value.request_tid == 1 &&
        value.credential_pid == value.native_pid && value.credential_uid == 1001 && value.credential_gid == 1001 &&
        value.replacement_capture_count == 1 && value.active_call_matches_request && value.current_selection_observed &&
        value.capture_unpublished && value.supplied_domain_matches_selected && value.image_sequence == 1 &&
        value.exec_sequence == 1 && value.domain_idle_before && value.sent_exec_checkin_replies == 1 &&
        value.reply_destination_matched && value.startup_bind_count == 1 && value.weak_process_expired &&
        value.weak_thread_expired && value.weak_attempt_expired && value.weak_domain_expired,
        "actual submission, authenticated RPC recipient and exact terminal owners are joined");
    require(value.mode == (refused ? NativeSubmissionObserver::Mode::RefuseReplacementCapture :
            NativeSubmissionObserver::Mode::Observe) &&
        value.admission_observed == (refused ? NativeSubmissionObserver::Admission::Sealed :
            NativeSubmissionObserver::Admission::Accepted) && value.completed == !refused &&
        value.seal_attempted == refused && value.seal_succeeded == refused &&
        value.current_after_refusal == refused && value.unpublished_after_refusal == refused &&
        value.reply_code == (refused ? -EIO : 0) && value.startup_admit_count == (refused ? 0u : 1u) &&
        value.startup_confirm_count == (refused ? 0u : 1u) && value.exec_complete_count == (refused ? 0u : 1u),
        "refusal and matched completion retain distinct real admission, reply and phase results");
    std::string output = ",\"submission_observation\":{\"format\":1,\"scope\":\"ordinary-replacement-submission\"";
    auto number = [&](const char* key, auto item) { output += ",\"" + std::string(key) + "\":" + std::to_string(item); };
    auto flag = [&](const char* key, bool item) { output += ",\"" + std::string(key) + "\":" + (item ? "true" : "false"); };
#define SUBMISSION_NUMBER(name) number(#name, value.name)
#define SUBMISSION_FLAG(name) flag(#name, value.name)
    SUBMISSION_FLAG(armed); SUBMISSION_FLAG(failed); SUBMISSION_NUMBER(failure);
    number("mode", static_cast<uint32_t>(value.mode));
    SUBMISSION_NUMBER(process_identity); SUBMISSION_NUMBER(thread_identity); SUBMISSION_NUMBER(native_pid);
    SUBMISSION_NUMBER(exec_checkin_count); SUBMISSION_FLAG(exec_checkin_factory_bound);
    SUBMISSION_NUMBER(request_process_identity); SUBMISSION_NUMBER(request_attempt); SUBMISSION_NUMBER(request_architecture);
    SUBMISSION_NUMBER(request_pid); SUBMISSION_NUMBER(request_tid); SUBMISSION_NUMBER(credential_pid);
    SUBMISSION_NUMBER(credential_uid); SUBMISSION_NUMBER(credential_gid); SUBMISSION_NUMBER(replacement_capture_count);
    SUBMISSION_FLAG(active_call_matches_request); SUBMISSION_FLAG(current_selection_observed);
    SUBMISSION_FLAG(capture_unpublished); SUBMISSION_FLAG(supplied_domain_matches_selected);
    SUBMISSION_NUMBER(image_sequence); SUBMISSION_NUMBER(exec_sequence); SUBMISSION_FLAG(domain_idle_before);
    SUBMISSION_FLAG(seal_attempted); SUBMISSION_FLAG(seal_succeeded);
    number("admission_observed", static_cast<uint32_t>(value.admission_observed));
    SUBMISSION_FLAG(completed); SUBMISSION_FLAG(current_after_refusal); SUBMISSION_FLAG(unpublished_after_refusal);
    SUBMISSION_NUMBER(sent_exec_checkin_replies); SUBMISSION_NUMBER(reply_code); SUBMISSION_FLAG(reply_destination_matched);
    SUBMISSION_NUMBER(startup_bind_count); SUBMISSION_NUMBER(startup_admit_count); SUBMISSION_NUMBER(startup_confirm_count);
    SUBMISSION_NUMBER(exec_complete_count); SUBMISSION_FLAG(weak_process_expired); SUBMISSION_FLAG(weak_thread_expired);
    SUBMISSION_FLAG(weak_attempt_expired); SUBMISSION_FLAG(weak_domain_expired);
#undef SUBMISSION_NUMBER
#undef SUBMISSION_FLAG
    return output + '}';
}

struct ObservationJson {
    std::string value = "{";
    void member(const char* key, const std::string& item) {
        if (value.size() != 1) value += ',';
        value += '"' + std::string(key) + "\":" + item;
    }
    template<class T> void number(const char* key, T item) { member(key, std::to_string(item)); }
    void flag(const char* key, bool item) { member(key, item ? "true" : "false"); }
    std::string finish() const { return value + '}'; }
};

// Diagnostic only: keep the first sticky failure and bounded route progress
// visible when the unchanged fail-closed check below aborts the native actor.
// A guest RETURN marker alone does not establish that Bind or its gate passed.
void reportReturningObserverFailure(const NativeSubmissionObserver::ReturningSnapshot& value) noexcept {
    if (!value.failed) return;
    const int savedError = errno;
    using NativeSubmissionObserver::ReturnRpc;
    auto rpc = [](const NativeSubmissionObserver::ReturningAttempt& row, ReturnRpc kind)
        -> const NativeSubmissionObserver::RpcSnapshot& { return row.rpc[static_cast<size_t>(kind)]; };
    const auto& a = value.attempt_a;
    const auto& b = value.attempt_b;
    char line[1024];
    const int length = snprintf(line, sizeof(line),
        "RETURNING_EXEC_OBSERVER_FAILURE code=%u a_attempt=%llu b_attempt=%llu "
        "stages=%u/%u/%u retry=%u alive=%u "
        "a_checkout=%u/%u a_bind=%u/%u a_cancel=%u/%u "
        "b_checkout=%u/%u b_bind=%u/%u b_checkin=%u/%u b_admit=%u/%u b_confirm=%u/%u b_complete=%u/%u\n",
        value.failure, static_cast<unsigned long long>(a.attempt), static_cast<unsigned long long>(b.attempt),
        value.bind_gate_count, value.bind_sent_stage_count, value.cancelled_stage_count,
        unsigned(value.retry_released), unsigned(value.process_thread_alive),
        rpc(a, ReturnRpc::Checkout).requests, rpc(a, ReturnRpc::Checkout).sent_replies,
        rpc(a, ReturnRpc::Bind).requests, rpc(a, ReturnRpc::Bind).sent_replies,
        rpc(a, ReturnRpc::Cancel).requests, rpc(a, ReturnRpc::Cancel).sent_replies,
        rpc(b, ReturnRpc::Checkout).requests, rpc(b, ReturnRpc::Checkout).sent_replies,
        rpc(b, ReturnRpc::Bind).requests, rpc(b, ReturnRpc::Bind).sent_replies,
        rpc(b, ReturnRpc::Checkin).requests, rpc(b, ReturnRpc::Checkin).sent_replies,
        rpc(b, ReturnRpc::Admit).requests, rpc(b, ReturnRpc::Admit).sent_replies,
        rpc(b, ReturnRpc::Confirm).requests, rpc(b, ReturnRpc::Confirm).sent_replies,
        rpc(b, ReturnRpc::Complete).requests, rpc(b, ReturnRpc::Complete).sent_replies);
    if (length > 0 && static_cast<size_t>(length) < sizeof(line))
        (void)fwrite(line, 1, static_cast<size_t>(length), stderr);
    else
        (void)fputs("RETURNING_EXEC_OBSERVER_FAILURE diagnostic exceeds bound\n", stderr);
    errno = savedError;
}

bool returningStage(NativeSubmissionObserver::ReturnStage stage,
        const NativeSubmissionObserver::ReturningSnapshot& value) noexcept {
    try {
        using NativeSubmissionObserver::ReturnRpc;
        using NativeSubmissionObserver::ReturnStage;
        const auto& a = value.attempt_a;
        const bool cancelled = stage == ReturnStage::Cancelled;
        const bool sent = stage != ReturnStage::Bind;
        auto replies = [&](ReturnRpc kind) { return a.rpc[static_cast<size_t>(kind)].sent_replies; };
        require(value.armed && !value.failed && value.process_thread_alive && a.attempt == 1 &&
            a.pending_selected_observed && a.credential_plan_observed && a.startup_bound_observed &&
            a.image_sequence_at_bind == 0 && a.exec_sequence_at_bind == 1 &&
            replies(ReturnRpc::Checkout) == 1 && replies(ReturnRpc::Bind) == (sent ? 1u : 0u) &&
            replies(ReturnRpc::Cancel) == (cancelled ? 1u : 0u) &&
            a.weak_attempt_expired == cancelled && a.weak_domain_expired == cancelled,
            "returning-exec control stage follows exact real replies and live owners");
        ObservationJson output;
        output.number("format", 1);
        output.member("phase", stage == ReturnStage::Bind ? "\"returning-exec-bind\"" :
            stage == ReturnStage::BindSent ? "\"returning-exec-bind-sent\"" : "\"returning-exec-cancelled\"");
        output.number("native_pid", value.native_pid);
        output.number("process_identity", value.process_identity);
        output.number("thread_identity", value.thread_identity);
        output.number("attempt", a.attempt);
        output.number("image_sequence", a.image_sequence_at_bind);
        output.number("exec_sequence", a.exec_sequence_at_bind);
        output.number("checkout_replies", replies(ReturnRpc::Checkout));
        output.number("bind_replies", replies(ReturnRpc::Bind));
        output.number("cancel_replies", replies(ReturnRpc::Cancel));
        output.flag("selected_pending", !cancelled);
        output.flag("idle_predecessor", cancelled && value.checkpoint.idle_predecessor);
        output.flag("weak_attempt_expired", a.weak_attempt_expired);
        output.flag("weak_domain_expired", a.weak_domain_expired);
        output.flag("process_thread_alive", value.process_thread_alive);
        const auto line = output.finish() + '\n';
        require(line.size() < 4096, "one bounded returning-exec control record");
        writeAll(STDOUT_FILENO, line.data(), line.size());
        // BindSent never waits: the controller still holds the child and can
        // consume this record before allowing any native syscall to continue.
        if (stage != ReturnStage::BindSent) expectByte(STDIN_FILENO, cancelled ? 'R' : 'B', 5000);
        return true;
    } catch (...) { return false; }
}

bool sameSigningState(const dserver_cs_state_t& a, const dserver_cs_state_t& b) {
#define SAME_SIGNING(name) if (a.name != b.name) return false
    SAME_SIGNING(version); SAME_SIGNING(size); SAME_SIGNING(status); SAME_SIGNING(signer);
    SAME_SIGNING(flags); SAME_SIGNING(darling_flags); SAME_SIGNING(code_signing_policy); SAME_SIGNING(csr_active_config);
    SAME_SIGNING(hash_type); SAME_SIGNING(platform); SAME_SIGNING(runtime_version);
    SAME_SIGNING(entitlements_length); SAME_SIGNING(der_entitlements_length); SAME_SIGNING(audit_pidversion);
    SAME_SIGNING(generation); SAME_SIGNING(image_offset); SAME_SIGNING(code_limit);
    SAME_SIGNING(exec_seg_base); SAME_SIGNING(exec_seg_limit); SAME_SIGNING(exec_seg_flags);
#undef SAME_SIGNING
    return !std::memcmp(a.cdhash, b.cdhash, sizeof(a.cdhash)) &&
        !std::memcmp(a.reserved2, b.reserved2, sizeof(a.reserved2)) &&
        !std::memcmp(a.team_id, b.team_id, sizeof(a.team_id)) &&
        !std::memcmp(a.identifier, b.identifier, sizeof(a.identifier));
}

std::string returningReceipt() {
    using namespace NativeSubmissionObserver;
    const auto value = returningSnapshot();
    require(value.armed && !value.failed && !value.failure && value.native_pid > 0 &&
        value.process_identity && value.thread_identity && value.request_pid == 1 && value.request_tid == 1 &&
        value.request_architecture == dserver_rpc_architecture_x86_64 && value.credential_pid == value.native_pid &&
        value.credential_uid == 1001 && value.credential_gid == 1001 && value.bind_gate_count == 1 &&
        value.bind_sent_stage_count == 1 && value.cancelled_stage_count == 1 && value.retry_released,
        "returning-exec exact authenticated routes and controller gates completed");
    const char* rpcNames[] = {"checkout", "bind", "cancel", "checkin", "admit", "confirm", "complete"};
    auto attempt = [&](const ReturningAttempt& row, bool second) {
        require(row.attempt == (second ? 2u : 1u) && row.image_sequence_at_bind == 0 &&
            row.exec_sequence_at_bind == row.attempt && row.pending_selected_observed &&
            row.credential_plan_observed && row.startup_bound_observed && row.source_inode && row.source_size &&
            row.weak_attempt_expired && row.weak_domain_expired,
            "each distinct selected attempt retains its real Bind and terminal weak-owner evidence");
        ObservationJson result, calls;
#define ATTEMPT_NUMBER(name) result.number(#name, row.name)
#define ATTEMPT_FLAG(name) result.flag(#name, row.name)
        ATTEMPT_NUMBER(attempt); ATTEMPT_NUMBER(image_sequence_at_bind); ATTEMPT_NUMBER(exec_sequence_at_bind);
        ATTEMPT_FLAG(pending_selected_observed); ATTEMPT_FLAG(credential_plan_observed); ATTEMPT_FLAG(startup_bound_observed);
        ATTEMPT_NUMBER(source_device); ATTEMPT_NUMBER(source_inode); ATTEMPT_NUMBER(source_size);
        constexpr const char* hex = "0123456789abcdef";
        std::string sourceDigest(64, '0');
        for (size_t index = 0; index < row.source_digest.size(); ++index) {
            sourceDigest[index * 2] = hex[row.source_digest[index] >> 4];
            sourceDigest[index * 2 + 1] = hex[row.source_digest[index] & 15];
        }
        result.member("source_sha256", '"' + sourceDigest + '"');
        ATTEMPT_FLAG(weak_attempt_expired); ATTEMPT_FLAG(weak_domain_expired);
#undef ATTEMPT_NUMBER
#undef ATTEMPT_FLAG
        for (size_t index = 0; index < row.rpc.size(); ++index) {
            const auto kind = static_cast<ReturnRpc>(index);
            const bool used = second ? kind != ReturnRpc::Cancel :
                (kind == ReturnRpc::Checkout || kind == ReturnRpc::Bind || kind == ReturnRpc::Cancel);
            const auto& rpc = row.rpc[index];
            require(rpc.requests == static_cast<uint32_t>(used) && rpc.sent_replies == static_cast<uint32_t>(used) &&
                rpc.reply_code == 0 && rpc.authenticated == used && rpc.destination_matched == used,
                "used RPCs have one real success reply; unused attempt phases stay absent");
            ObservationJson call;
            call.number("requests", rpc.requests); call.number("sent_replies", rpc.sent_replies);
            call.number("reply_code", rpc.reply_code); call.flag("authenticated", rpc.authenticated);
            call.flag("destination_matched", rpc.destination_matched); calls.member(rpcNames[index], call.finish());
        }
        result.member("rpc", calls.finish()); return result.finish();
    };
    ObservationJson output, checkpoint, submission;
    output.number("format", 1); output.member("scope", "\"ordinary-returning-exec\"");
#define RETURN_NUMBER(name) output.number(#name, value.name)
#define RETURN_FLAG(name) output.flag(#name, value.name)
    RETURN_FLAG(armed); RETURN_FLAG(failed); RETURN_NUMBER(failure);
    RETURN_NUMBER(native_pid); RETURN_NUMBER(process_identity); RETURN_NUMBER(thread_identity);
    RETURN_NUMBER(request_pid); RETURN_NUMBER(request_tid); RETURN_NUMBER(request_architecture);
    RETURN_NUMBER(credential_pid); RETURN_NUMBER(credential_uid); RETURN_NUMBER(credential_gid);
    RETURN_NUMBER(bind_gate_count); RETURN_NUMBER(bind_sent_stage_count); RETURN_NUMBER(cancelled_stage_count);
    RETURN_FLAG(retry_released);
#undef RETURN_NUMBER
#undef RETURN_FLAG
    output.member("attempt_a", attempt(value.attempt_a, false));
    output.member("attempt_b", attempt(value.attempt_b, true));
    const auto& held = value.checkpoint;
#define CHECKPOINT_FLAG(name) require(held.name, "held original-image checkpoint preserves " #name); checkpoint.flag(#name, held.name)
    CHECKPOINT_FLAG(idle_predecessor); CHECKPOINT_FLAG(same_process_thread); CHECKPOINT_FLAG(memory_owner_same);
    CHECKPOINT_FLAG(memory_identity_same); CHECKPOINT_FLAG(committed_credentials_same); CHECKPOINT_FLAG(groups_same);
    CHECKPOINT_FLAG(signing_same); CHECKPOINT_FLAG(accepted_signing_same); CHECKPOINT_FLAG(process_thread_alive);
    CHECKPOINT_FLAG(weak_attempt_expired); CHECKPOINT_FLAG(weak_domain_expired);
#undef CHECKPOINT_FLAG
    require(held.image_sequence == 0 && held.last_exec_attempt == 1, "cancelled A left the predecessor image current");
    checkpoint.number("image_sequence", held.image_sequence); checkpoint.number("last_exec_attempt", held.last_exec_attempt);
    output.member("checkpoint", checkpoint.finish());
    const auto& capture = value.replacement_submission;
    require(capture.attempt == 2 && capture.image_sequence == 2 && capture.exec_sequence == 2 &&
        capture.capture_count == 1 && capture.active_call_matches_request && capture.current_selection_observed &&
        capture.capture_unpublished && capture.supplied_domain_matches_selected && capture.domain_idle_before &&
        capture.admission_observed == Admission::Accepted && capture.completed && !capture.seal_attempted &&
        capture.pre_completion_credentials_same,
        "fresh B completed through the unchanged retained submission and actual Checkin");
#define CAPTURE_NUMBER(name) submission.number(#name, capture.name)
#define CAPTURE_FLAG(name) submission.flag(#name, capture.name)
    CAPTURE_NUMBER(attempt); CAPTURE_NUMBER(image_sequence); CAPTURE_NUMBER(exec_sequence); CAPTURE_NUMBER(capture_count);
    CAPTURE_FLAG(active_call_matches_request); CAPTURE_FLAG(current_selection_observed); CAPTURE_FLAG(capture_unpublished);
    CAPTURE_FLAG(supplied_domain_matches_selected); CAPTURE_FLAG(domain_idle_before);
    submission.number("admission_observed", static_cast<uint32_t>(capture.admission_observed));
    CAPTURE_FLAG(completed); CAPTURE_FLAG(seal_attempted); CAPTURE_FLAG(pre_completion_credentials_same);
#undef CAPTURE_NUMBER
#undef CAPTURE_FLAG
    output.member("replacement_submission", submission.finish());
    return ",\"returning_exec_observation\":" + output.finish();
}

void observe(Server* server, pid_t childPid, int control, std::string caseName,
        bool pipeStreams, bool regularRead, bool ordinaryReplacement, bool closedStderr,
        bool contextLifecycle, bool inverseLifetime, bool refusalProfile, bool returningExec,
        bool selectedChildExec, StartupPipePeers peers) {
    try {
        StreamCapture streams(std::move(peers));
        const bool captureRefused = caseName == "ordinary-replacement-capture-refused";
        const bool invalidPolicy = caseName == "ordinary-visudo-invalid";
        const bool parser = invalidPolicy || caseName == "ordinary-visudo-parser";
        const bool version = caseName == "ordinary-sudo-version";
        const bool userExec = parser || version || caseName == "ordinary-user-exec";
        const bool upstream = parser || version;
        const char* preMarker = version ? versionExecPre : parser ? parserExecPre :
            userExec ? userExecPre : ordinaryExecPre;
        const char* postMarker = userExec ? userExecPost : closedStderr ? ordinaryExecPostClosedStderr : ordinaryExecPost;
        const std::string beforePost = std::string(preMarker) + (returningExec ? ordinaryExecReturn : "");
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(35);
        FD childExit(static_cast<int>(syscall(SYS_pidfd_open, childPid, 0)));
        require(childExit.fd() >= 0, "observe original child exit through a pidfd");
        std::shared_ptr<Process> process;
        std::shared_ptr<Thread> thread;
        bool inverseDetached = false, inverseIdentityObserved = false;
        dserver_cs_state_t inverseSigning{};
        uint64_t initialSigningGeneration = 0;
        bool credentialsObserved = false;
        bool memoryObserved = false;
        const bool initialRefusalGate = regularRead && (caseName == "unsigned" || caseName == "tampered");
        bool initialRefusalReleased = false;
        RetainedImageMemoryFixture::InitialOwnerObservation memory{};
        std::weak_ptr<const RetainedImageMemory> memoryLifetime;
        RetainedImageMemoryFixture::SelectedExecObservation initialExec{}, completedExec{};
        std::weak_ptr<const RetainedImageMemory> replacementLifetime;
        std::unique_ptr<OwnedContextLifecycle> lifecycle;
        std::unique_ptr<OwnedContextInverseLifetime> inverse;
        bool preReleased = false, postReleased = false, returnReleased = false;
        bool missedVersionSnapshot = false;
        int status = 0;
        while (true) {
            if (!process && !inverseDetached) {
                auto found = processRegistry().lookupEntryByID(childPid);
                if (found) {
                    process = *found;
                    auto state = process->codeSigningState();
                    require(state.generation > 0 && state.code_signing_policy == dserver_code_signing_policy_enforce,
                        "first observed guest signing state has enforcement and an identity");
                    initialSigningGeneration = state.generation;
                }
            }
            if (!thread && !inverseDetached) { auto found = threadRegistry().lookupEntryByID(childPid); if (found) thread = *found; }
            if (regularRead && process && !memoryObserved) {
                const int result = RetainedImageMemoryFixture::observeInitialOwner(*process, memory, memoryLifetime);
                require(result == 0 || result == -ENOENT || result == -ESRCH,
                    "bounded observation of the published initial image owner");
                if (!result) {
                    require(memory.binding.format == 1 && memory.binding.nativeProcess == childPid &&
                        memory.binding.processIdentity == process->eternalID() && !memory.binding.imageSequence &&
                        memory.memoryDescriptor > 2 && memory.memoryInode,
                        "actual memory owner matches original Process and initial image sequence");
                    memoryObserved = true;
                }
            }
            if (process && !credentialsObserved && !ordinaryReplacement) {
                dserver_process_info_t info{};
                if (process->credentialSnapshot(info) == 0) {
                    require(info.real_uid == 0 && info.effective_uid == 0 && info.saved_uid == 0 &&
                        info.real_gid == 0 && info.effective_gid == 0 && info.saved_gid == 0,
                        "initial guest identity comes from actual dtape task");
                    credentialsObserved = true;
                }
            }
            if (initialRefusalGate && !initialRefusalReleased && process && thread &&
                    credentialsObserved && memoryObserved) {
                require(NativeSubmissionObserver::releaseInitialReplyGate(),
                    "release initial refusal only after the live owner and credentials were observed");
                initialRefusalReleased = true;
            }
            if (pipeStreams) streams.drain();
            if (returningExec && preReleased) {
                const bool dispatched = NativeSubmissionObserver::dispatchReturningStages();
                if (!dispatched)
                    reportReturningObserverFailure(NativeSubmissionObserver::returningSnapshot());
                require(dispatched, "returning-exec sent stage observes live owners outside sender locks");
            }
            if (ordinaryReplacement && process && thread && memoryObserved) {
                if (!preReleased && streams.output.find(preMarker) != std::string::npos) {
                    require(streams.output == preMarker, "exact ordinary pre-exec guest marker");
                    std::weak_ptr<const RetainedImageMemory> initialLifetime;
                    const int result = RetainedImageMemoryFixture::observeSelectedExecIdle(*process,
                        initialExec, initialLifetime);
                    require(result == 0 || result == -EAGAIN,
                        "observe held initial image without a pending execution or credential wait");
                    if (!result) {
                        require(initialExec.memory.binding.format == 1 && !initialExec.memory.binding.imageSequence &&
                            initialExec.memory.binding.nativeProcess == childPid &&
                            initialExec.memory.binding.processIdentity == memory.binding.processIdentity &&
                            !initialExec.lastExecAttempt && !initialLifetime.owner_before(memoryLifetime) &&
                            !memoryLifetime.owner_before(initialLifetime) && initialExec.acceptedSigningImage &&
                            initialExec.signing.status == dserver_cs_status_valid &&
                            initialExec.signing.code_signing_policy == dserver_code_signing_policy_enforce &&
                            (initialExec.signing.flags & CS_VALID) &&
                            initialExec.signing.generation == initialSigningGeneration,
                            "initial selected identity, owner and accepted signing match before release");
                        requireOrdinaryCredentials(initialExec, userExec);
                        credentialsObserved = true;
                        if (refusalProfile)
                            require(NativeSubmissionObserver::arm(captureRefused ?
                                NativeSubmissionObserver::Mode::RefuseReplacementCapture :
                                NativeSubmissionObserver::Mode::Observe, process, thread, childPid),
                                "arm one fixture submission observer for the exact live pre-exec guest");
                        if (returningExec)
                            require(NativeSubmissionObserver::armReturning(process, thread, childPid, returningStage,
                                initialExec.credentials, initialExec.tainted),
                                "arm read-only exact returning-exec RPC and pending-owner observations");
                        if (contextLifecycle) {
                            lifecycle = std::make_unique<OwnedContextLifecycle>(process, thread);
                            lifecycle->retainPredecessor();
                        }
                        if (inverseLifetime) {
                            inverse = std::make_unique<OwnedContextInverseLifetime>(process, thread);
                            inverse->retainPredecessor();
                        }
                        writeAll(streams.peers.input.fd(), "E", 1);
                        preReleased = true;
                    }
                }
                if (returningExec && !returnReleased && streams.output.find(ordinaryExecReturn) != std::string::npos) {
                    require(preReleased && streams.output == beforePost,
                        "real returned E2BIG marker follows the original guest PRE checkpoint");
                    RetainedImageMemoryFixture::SelectedExecObservation after{};
                    std::weak_ptr<const RetainedImageMemory> afterLifetime;
                    const int result = RetainedImageMemoryFixture::observeSelectedExecIdle(*process, after, afterLifetime);
                    require(result == 0 || result == -EAGAIN,
                        "returned exec leaves no prepared, pending, active or incomplete replacement state");
                    const auto route = NativeSubmissionObserver::returningSnapshot();
                    reportReturningObserverFailure(route);
                    require(!route.failed, "returning exec retains valid authenticated request/reply routes");
                    if (!result && route.attempt_a.rpc[static_cast<size_t>(NativeSubmissionObserver::ReturnRpc::Cancel)].sent_replies == 1 &&
                        route.attempt_a.weak_attempt_expired && route.attempt_a.weak_domain_expired) {
                        NativeSubmissionObserver::ReturningCheckpoint held;
                        held.idle_predecessor = true;
                        {
                            auto currentProcess = processRegistry().lookupEntryByID(childPid);
                            auto currentThread = threadRegistry().lookupEntryByID(childPid);
                            held.same_process_thread = currentProcess && *currentProcess == process &&
                                currentThread && *currentThread == thread && thread->process() == process;
                        }
                        held.process_thread_alive = !process->isDead() && !thread->isDead();
                        held.memory_owner_same = !afterLifetime.owner_before(memoryLifetime) &&
                            !memoryLifetime.owner_before(afterLifetime);
                        const auto& oldMemory = initialExec.memory;
                        const auto& currentMemory = after.memory;
                        held.memory_identity_same = currentMemory.binding.format == oldMemory.binding.format &&
                            currentMemory.binding.nativeProcess == oldMemory.binding.nativeProcess &&
                            currentMemory.binding.processIdentity == oldMemory.binding.processIdentity &&
                            currentMemory.binding.imageSequence == oldMemory.binding.imageSequence &&
                            currentMemory.memoryDescriptor == oldMemory.memoryDescriptor &&
                            currentMemory.memoryDevice == oldMemory.memoryDevice && currentMemory.memoryInode == oldMemory.memoryInode;
                        const auto& prior = initialExec.credentials;
                        const auto& current = after.credentials;
                        held.committed_credentials_same = NativeSubmissionObserver::sameCommittedIDs(current, prior) &&
                            after.tainted == initialExec.tainted;
                        held.groups_same = NativeSubmissionObserver::sameGroups(current, prior);
                        held.signing_same = sameSigningState(after.signing, initialExec.signing);
                        held.accepted_signing_same = after.acceptedSigningImage && initialExec.acceptedSigningImage;
                        held.image_sequence = after.memory.binding.imageSequence;
                        held.last_exec_attempt = after.lastExecAttempt;
                        requireOrdinaryCredentials(after);
                        require(NativeSubmissionObserver::returningCheckpoint(held),
                            "exact cancellation, live unchanged predecessor and weak A expiry precede external retry authorization");
                        writeAll(streams.peers.input.fd(), "R", 1);
                        returnReleased = true;
                    }
                }
                // Neither program emits a fixture handshake. The parser waits
                // on stdin. The version command can exit immediately, so a
                // missed live observation must fail even with exact stderr.
                bool upstreamReady = false;
                if (upstream && preReleased && !postReleased) {
                    const auto signing = process->codeSigningState();
                    upstreamReady = signing.generation > initialSigningGeneration &&
                        signing.status == dserver_cs_status_valid;
                }
                if (!captureRefused && !postReleased && !missedVersionSnapshot &&
                    (upstream ? upstreamReady : streams.output.find(postMarker) != std::string::npos)) {
                    require(preReleased && (!returningExec || returnReleased) && streams.output == beforePost + (upstream ? "" : postMarker),
                        "post-exec observation follows the exact released initial image");
                    {
                        // Registry lookup owners must die before the inverse
                        // case drops the outer owners and writes X below.
                        auto currentProcess = processRegistry().lookupEntryByID(childPid);
                        auto currentThread = threadRegistry().lookupEntryByID(childPid);
                        if (version && (!currentProcess || !currentThread))
                            missedVersionSnapshot = true;
                        else
                            require(currentProcess && *currentProcess == process && currentThread && *currentThread == thread &&
                                thread->process() == process, "selected exec retains the exact registered Process and main Thread");
                    }
                    const int result = missedVersionSnapshot ? -ESRCH :
                        RetainedImageMemoryFixture::observeSelectedExecIdle(*process, completedExec, replacementLifetime);
                    // A lost observation is terminal. Reap and drain strictly for
                    // failure evidence, without accepting any later snapshot.
                    if (version && result == -ESRCH)
                        missedVersionSnapshot = true;
                    // Signing may advance before the selected replacement becomes
                    // idle. Both upstream programs lack a guest POST barrier.
                    require(missedVersionSnapshot || result == 0 || result == -EAGAIN || (upstream && result == -EBUSY),
                        "observe held post-exec guest only after selected completion is idle");
                    if (!result) {
                        const auto& replacement = completedExec.memory;
                        require(replacement.binding.format == 2 && replacement.binding.nativeProcess == childPid &&
                            replacement.binding.processIdentity == memory.binding.processIdentity &&
                            replacement.binding.imageSequence == (returningExec ? 2u : 1u) &&
                            completedExec.lastExecAttempt == (returningExec ? 2u : 1u) &&
                            replacement.memoryDescriptor > 2 && replacement.memoryInode &&
                            (replacementLifetime.owner_before(memoryLifetime) || memoryLifetime.owner_before(replacementLifetime)) &&
                            completedExec.acceptedSigningImage && completedExec.signing.status == dserver_cs_status_valid &&
                            completedExec.signing.code_signing_policy == dserver_code_signing_policy_enforce &&
                            (completedExec.signing.flags & CS_VALID) && completedExec.signing.image_offset == 0 &&
                            completedExec.signing.generation > initialSigningGeneration,
                            "one exact completed attempt has a fresh matching owner and accepted thin image");
                        requireOrdinaryCredentials(completedExec, userExec);
                        if (contextLifecycle) {
                            require(lifecycle != nullptr, "selected lifecycle has its own retained predecessor");
                            lifecycle->observeReplacementAndRelease();
                        }
                        if (inverseLifetime) {
                            require(inverse != nullptr, "selected inverse control has its own retained predecessor");
                            inverse->observeReplacementAndReleaseCurrent();
                            require(credentialsObserved && process->id() == childPid && process->nsid() == 1 &&
                                thread->id() == childPid && thread->nsid() == 1 && thread->process() == process,
                                "inverse identity is observed while the exact replacement guest is held");
                            inverseIdentityObserved = true;
                            inverseSigning = process->codeSigningState();
                            inverse->releaseFixtureContextOwners(process, thread);
                            inverseDetached = true;
                        }
                        if (invalidPolicy)
                            writeAll(streams.peers.input.fd(), invalidParserInput, sizeof(invalidParserInput) - 1);
                        else if (parser)
                            writeAll(streams.peers.input.fd(), parserInput, sizeof(parserInput) - 1);
                        else if (!version)
                            writeAll(streams.peers.input.fd(), "X", 1);
                        streams.peers.input = FD();
                        postReleased = true;
                    }
                }
            }
            // This observer is a sibling of the thread that cloned the child.
            // Wait for the pidfd to signal actual exit before reaping: a plain
            // waitpid here could consume the Server's ptrace stop instead.
            struct pollfd exitEvent{childExit.fd(), POLLIN, 0};
            int ready = poll(&exitEvent, 1, 0);
            require((ready >= 0 || errno == EINTR) && !(exitEvent.revents & (POLLERR | POLLNVAL)) &&
                    std::chrono::steady_clock::now() < deadline,
                "bounded original Mach-O child execution and reap");
            if (ready > 0 && (exitEvent.revents & POLLIN)) {
                const pid_t ended = waitpid(childPid, &status, WNOHANG);
                const int waitError = ended < 0 ? errno : 0;
                // A readable pidfd does not make a nonblocking wait infallible.
                // Pending and interrupted waits return to the same bounded poll.
                if (ended != 0 && !(ended < 0 && waitError == EINTR)) {
                    const bool terminal = ended == childPid && (WIFEXITED(status) || WIFSIGNALED(status));
                    if (!terminal)
                        fprintf(stderr, "Mach-O reap: child=%d result=%d error=%d status=%d revents=%d\n",
                            int(childPid), int(ended), waitError, status, int(exitEvent.revents));
                    require(terminal, "original Mach-O child reached a terminal wait status");
                    break;
                }
            }
            std::this_thread::yield();
        }
        if (captureRefused) streams.peers.input = FD();
        if (pipeStreams) {
            const auto streamDeadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);
            while (!streams.outputEof || !streams.errorEof) {
                streams.drain();
                if (std::chrono::steady_clock::now() >= streamDeadline) {
                    const auto outputTail = streams.output.substr(streams.output.size() > 256 ? streams.output.size() - 256 : 0);
                    const auto errorTail = streams.error.substr(streams.error.size() > 256 ? streams.error.size() - 256 : 0);
                    fprintf(stderr, "final stream state: wait_status=%d exited=%d exit_code=%d signaled=%d signal=%d output_eof=%d error_eof=%d output_tail=%.*s error_tail=%.*s\n",
                        status, int(WIFEXITED(status)), WIFEXITED(status) ? WEXITSTATUS(status) : -1,
                        int(WIFSIGNALED(status)), WIFSIGNALED(status) ? WTERMSIG(status) : -1,
                        int(streams.outputEof), int(streams.errorEof), int(outputTail.size()), outputTail.c_str(),
                        int(errorTail.size()), errorTail.c_str());
                    require(false, "final stream closure exposes EOF");
                }
                std::this_thread::yield();
            }
        }
        close(control);
        if (version) {
            const bool denied = WIFEXITED(status) && WEXITSTATUS(status) == 1 &&
                streams.output == beforePost && streams.error == std::string(streamError) + versionError;
            if (!denied || missedVersionSnapshot || !postReleased)
                fprintf(stderr, "version request: wait_status=%d expected_refusal=%d live_snapshot=%d\n",
                    status, int(denied), int(postReleased));
            require(denied, "ordinary version request returned an unexpected result");
            require(!missedVersionSnapshot && postReleased, "version request ended without a live successor snapshot");
        }
        dserver_cs_state_t signing{};
        if (inverseLifetime) {
            require(inverseDetached && inverseIdentityObserved && inverse && inverse->readyForGuestExit() &&
                !process && !thread, "inverse guest exited after all fixture C++ owners were released");
            // This is the live X-barrier value, not a post-exit Process query.
            signing = inverseSigning;
        } else {
            require(process && thread && credentialsObserved && process->id() == childPid && process->nsid() == 1 &&
                thread->id() == childPid && thread->nsid() == 1 && thread->process() == process,
                "original child registered real authenticated Process and Thread");
            signing = process->codeSigningState();
        }
        require(!regularRead || memoryObserved, "initial memory owner was observed before child retirement");
        require(!initialRefusalGate || (initialRefusalReleased && NativeSubmissionObserver::initialReplyGatePassed()),
            "short-lived initial refusal passed the actual check-in reply observation gate");
        require(signing.code_signing_policy == dserver_code_signing_policy_enforce &&
            initialSigningGeneration > 0 && (ordinaryReplacement && !captureRefused ?
                postReleased && signing.generation == completedExec.signing.generation &&
                    signing.generation > initialSigningGeneration : signing.generation == initialSigningGeneration),
            "actual Process signing generation matches its explicit initial or replacement mode");
        if (captureRefused)
            require(refusalProfile && preReleased && !postReleased && streams.output == ordinaryExecPre &&
                streams.error == std::string(streamError) + "Failed to checkin with darlingserver\n",
                "refused replacement emits only the original guest marker and terminal loader checkin error");
        else if (version)
            require(preReleased && postReleased, "ordinary version request observed across exec");
        else if (parser)
            require(preReleased && postReleased && streams.output == beforePost + (invalidPolicy ? "" : parserOutput),
                "the parser returned the exact syntax result after the fixed input was sent");
        else if (ordinaryReplacement)
            require(preReleased && postReleased && streams.output ==
                beforePost + postMarker + ordinaryExecDone && (!returningExec || returnReleased),
                "one pre-image and one post-image guest complete the bounded ordinary replacement handshake");
        if (selectedChildExec)
            require(streams.output.find(
                "MACH_SELECTED_CHILD_EXEC_READY cwd=1 offset=1 metadata=1\n"
                "MACH_SELECTED_CHILD_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 groups=0 tainted=1 streams=1\n"
                "MACH_SELECTED_CHILD_EXEC_DONE child=1 cwd=1 offset=1 metadata=1\n") != std::string::npos,
                "selected child replacement completes the exact guest stream handshake");
        if (contextLifecycle)
            require(lifecycle && lifecycle->completed(),
                "selected owned context control completed before the ordinary guest exited");
        const bool signedCase = caseName == "signed" || ordinaryReplacement;
        const uint32_t expected = signedCase ? dserver_cs_status_valid : caseName == "unsigned" ?
            dserver_cs_status_unsigned : dserver_cs_status_invalid;
        // This original child is PID 1 in its own namespace. Linux filters
        // its same-namespace self SIGKILL, so mldr's existing terminal _exit(1)
        // remains the observed refusal. Do not change production signal code
        // or reinterpret this as an ordinary post-startup exec termination.
        require(signing.status == expected && WIFEXITED(status) && WEXITSTATUS(status) == (signedCase && !captureRefused && !version && !invalidPolicy ? 0 : 1),
            "observed signing classification and exact namespace-init termination");
        require(server->startupFilesystem().source() == StartupFilesystem::Source::Composefs &&
            server->installationDeclarations().state() == InstallationDeclarations::State::Empty,
            "actual Server keeps selected source without loading legacy declarations");
        okay(server->startupFilesystem().status(), "selected owner confinement survives first launch");
        process.reset(); thread.reset();
        const auto retirement = std::chrono::steady_clock::now() + std::chrono::seconds(5);
        while (processRegistry().lookupEntryByID(childPid) || threadRegistry().lookupEntryByID(childPid)) {
            require(std::chrono::steady_clock::now() < retirement, "actual Process and Thread retirement is bounded");
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        }
        if (refusalProfile) {
            while (!NativeSubmissionObserver::ownersExpired()) {
                require(!NativeSubmissionObserver::snapshot().failed && std::chrono::steady_clock::now() < retirement,
                    "exact observed Process, Thread, attempt and domain owners expire after terminal cleanup");
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            }
        }
        if (returningExec) {
            while (!NativeSubmissionObserver::returningOwnersExpired()) {
                require(!NativeSubmissionObserver::returningSnapshot().failed &&
                    std::chrono::steady_clock::now() < retirement,
                    "both observed attempts retire after the exact Process and Thread terminate");
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            }
        }
        // The retained predecessor's production C++ pins may keep image-owner
        // state reachable. Complete the inverse release before those separate
        // existing memory-owner expiry checks, using the same deadline.
        if (inverseLifetime) inverse->completeAfterGuestExit(childPid, retirement);
        if (regularRead) {
            while (!memoryLifetime.expired()) {
                require(std::chrono::steady_clock::now() < retirement, "initial image memory owner retires after accepted work");
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            }
        }
        if (ordinaryReplacement && !captureRefused) {
            while (!replacementLifetime.expired()) {
                require(std::chrono::steady_clock::now() < retirement,
                    "replacement image memory owner retires after the same Process and accepted work");
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            }
        }
        if (contextLifecycle) {
            while (!lifecycle->observeDestructionAfterExit()) {
                require(std::chrono::steady_clock::now() < retirement,
                    "exact predecessor Task and Thread deallocations complete within the existing retirement bound");
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            }
        }
        const auto streamReceipt = pipeStreams ? streams.receipt(captureRefused ? StreamOutcome::ReplacementCaptureRefused :
            invalidPolicy ? StreamOutcome::InvalidPolicyRejected :
            version ? StreamOutcome::OrdinaryVersionDenied :
            signedCase ? StreamOutcome::GuestCompleted : StreamOutcome::InitialRejected) : std::string();
        const auto memoryReceipt = regularRead ?
            ",\"initial_image_memory\":{\"format\":1,\"native_process\":" + std::to_string(memory.binding.nativeProcess) +
            ",\"process_identity\":" + std::to_string(memory.binding.processIdentity) +
            ",\"image_sequence\":" + std::to_string(memory.binding.imageSequence) +
            ",\"memory_descriptor\":" + std::to_string(memory.memoryDescriptor) +
            ",\"memory_device\":" + std::to_string(memory.memoryDevice) +
            ",\"memory_inode\":" + std::to_string(memory.memoryInode) +
            ",\"published_owner_observed\":true,\"owner_retired\":true}" : std::string();
        std::string replacementReceipt;
        if (ordinaryReplacement && !captureRefused) {
            const auto& replacement = completedExec.memory;
            const auto lifecycleReceipt = contextLifecycle ?
                ",\"ordinary_context_lifecycle\":{\"format\":2,"
                "\"scope\":\"owned-current-context-and-native-predecessor-free\","
                "\"native_process\":" + std::to_string(replacement.binding.nativeProcess) +
                ",\"process_identity\":" + std::to_string(replacement.binding.processIdentity) +
                ",\"attempt\":" + std::to_string(completedExec.lastExecAttempt) +
                ",\"image_sequence\":" + std::to_string(replacement.binding.imageSequence) +
                ",\"predecessor_current_observed\":true,\"predecessor_refs_retained\":true,"
                "\"replacement_current_observed\":true,\"distinct_task_thread\":true,"
                "\"predecessor_refs_released\":true,\"replacement_refs_released\":true,"
                "\"own_task_refs_released\":2,\"own_thread_refs_released\":2,"
                "\"replacement_survived_release\":true,\"tracer_disposition_preserved\":true,"
                "\"guest_tracer_present\":false,\"predecessor_final_destruction_observed\":true,"
                "\"all_old_work_retired\":false,\"mach_observer_retirement_qualified\":false,"
                "\"observer_reset_qualified\":false" + lifecycle->destructionReceipt() + "}" : std::string();
            const auto inverseReceipt = inverseLifetime ? inverse->receipt(completedExec) : std::string();
            replacementReceipt = ",\"ordinary_replacement\":{\"format\":1,\"scope\":\"ordinary-selected-replacement\","
                "\"native_process\":" + std::to_string(replacement.binding.nativeProcess) +
                ",\"process_identity\":" + std::to_string(replacement.binding.processIdentity) +
                ",\"attempt\":" + std::to_string(completedExec.lastExecAttempt) +
                ",\"image_sequence\":" + std::to_string(replacement.binding.imageSequence) +
                ",\"last_exec_attempt\":" + std::to_string(completedExec.lastExecAttempt) +
                ",\"signing_initial_generation\":" + std::to_string(initialSigningGeneration) +
                ",\"signing_generation\":" + std::to_string(completedExec.signing.generation) +
                ",\"signing_status\":" + std::to_string(completedExec.signing.status) +
                ",\"signing_policy\":" + std::to_string(completedExec.signing.code_signing_policy) +
                ",\"initial_credentials\":" + credentialReceipt(initialExec) +
                ",\"replacement_credentials\":" + credentialReceipt(completedExec) +
                ",\"accepted_image_observed\":true,\"completed_idle\":true,\"fresh_owner_observed\":true,"
                "\"initial_owner_retired\":true,\"replacement_owner_retired\":true,"
                "\"pre_guest_marker\":true," +
                (version ? "\"non_setid_observed\":true,\"version_refusal_verified\":true," :
                 parser ? "\"parser_input_released\":true,\"parser_stdout_verified\":true," :
                          "\"post_guest_marker\":true,\"post_guest_done\":true,") +
                "\"restricted_startup_qualified\":false,\"selected_fork_qualified\":false,\"sudo_qualified\":false,"
                "\"replacement_image_memory\":{\"format\":2,\"native_process\":" +
                    std::to_string(replacement.binding.nativeProcess) +
                ",\"process_identity\":" + std::to_string(replacement.binding.processIdentity) +
                ",\"image_sequence\":" + std::to_string(replacement.binding.imageSequence) +
                ",\"memory_descriptor\":" + std::to_string(replacement.memoryDescriptor) +
                ",\"memory_device\":" + std::to_string(replacement.memoryDevice) +
                ",\"memory_inode\":" + std::to_string(replacement.memoryInode) + "}" + lifecycleReceipt + inverseReceipt + "}";
        }
        const auto submission = refusalProfile ? submissionReceipt(captureRefused) :
            returningExec ? returningReceipt() : std::string();
        printf("{\"passed\":true,\"case\":\"%s\",\"checks\":%u,\"child_status\":%d,\"signing_status\":%u,\"signing_policy\":%u,\"signing_initial_generation\":%llu,\"signing_generation\":%llu,\"actual_server_loop\":true,\"original_child_checkin\":true,\"actual_process_thread\":true,\"%s\":true,\"selected_owner_retained\":true,\"client_reaped\":true,\"registries_retired\":true,\"public_guest_file_syscalls_qualified\":false,\"managed_exec_qualified\":false%s%s%s%s}\n",
            caseName.c_str(), checks.load(), status, signing.status, signing.code_signing_policy,
            static_cast<unsigned long long>(initialSigningGeneration),
            static_cast<unsigned long long>(signing.generation),
            userExec ? "guest_user_credentials" : "guest_root_credentials", streamReceipt.c_str(), memoryReceipt.c_str(), replacementReceipt.c_str(), submission.c_str());
        fflush(stdout);
    } catch (const std::exception& error) {
        fprintf(stderr, "FAIL initial Mach-O observer: %s (errno=%d)\n", error.what(), errno); _exit(1);
    }
}
}

int main(int argc, char** argv) {
    try {
        const bool contextLifecycle = argc == 26 && !strcmp(argv[25], "--ordinary-context-lifecycle");
        const bool inverseLifetime = argc == 26 && !strcmp(argv[25], "--ordinary-inverse-lifetime");
        const bool refusalProfile = argc == 26 && !strcmp(argv[25], "--ordinary-replacement-refusal");
        const bool returningProfile = argc == 26 && !strcmp(argv[25], "--ordinary-returning-exec");
        const bool parserProfile = argc == 26 && !strcmp(argv[25], "--visudo-parser");
        const bool versionProfile = argc == 26 && !strcmp(argv[25], "--sudo-version");
        const bool userProfile = parserProfile || versionProfile || (argc == 26 && !strcmp(argv[25], "--ordinary-user-exec"));
        const bool closedStderr = (argc == 25 || contextLifecycle || inverseLifetime || refusalProfile || returningProfile) &&
            !strcmp(argv[24], "--ordinary-replacement-closed-stderr");
        const bool ordinaryReplacement = closedStderr || ((argc == 25 || contextLifecycle || inverseLifetime || refusalProfile || returningProfile || userProfile) &&
            !strcmp(argv[24], "--ordinary-replacement"));
        const bool selectedFork = (argc == 25 || argc == 26) && !strcmp(argv[24], "--selected-fork");
        const bool selectedChildExec = argc == 26 && selectedFork && !strcmp(argv[25], "--selected-child-exec");
        const bool pathQueries = (argc == 24 || selectedFork || ordinaryReplacement) && !strcmp(argv[23], "--path-queries");
        const bool directoryEnumeration = (argc == 23 || pathQueries) && !strcmp(argv[22], "--directory-enumeration");
        const bool directoryDescriptions = (argc == 22 || directoryEnumeration) && !strcmp(argv[21], "--directory-descriptions");
        const bool regularRead = (argc == 21 || directoryDescriptions) && !strcmp(argv[20], "--regular-file-read");
        const bool pipeStreams = (argc == 20 || regularRead) && !strcmp(argv[19], "--startup-pipe-streams");
        require((argc == 19 || pipeStreams) && !strcmp(argv[1], "--installed") && !strcmp(argv[13], "--initial-macho") &&
            (argc != 26 || contextLifecycle || inverseLifetime || refusalProfile || returningProfile ||
                parserProfile || versionProfile || userProfile || selectedChildExec), "fixed initial fixture arguments");
        for (int index : {2, 5, 7, 10, 11, 12, 14, 15, 16}) require(argv[index][0] == '/', "absolute fixture input");
        const std::string caseName(argv[18]);
        const bool returningExec = caseName == "ordinary-replacement-returning-exec";
        const bool invalidPolicy = caseName == "ordinary-visudo-invalid";
        const bool parser = invalidPolicy || caseName == "ordinary-visudo-parser";
        const bool version = caseName == "ordinary-sudo-version";
        const bool userExec = parser || version || caseName == "ordinary-user-exec";
        require((caseName == "signed" || caseName == "unsigned" || caseName == "tampered" ||
                caseName == "ordinary-replacement" || caseName == "ordinary-replacement-closed-stderr" ||
                caseName == "ordinary-replacement-inverse-lifetime" || caseName == "ordinary-replacement-capture-refused" || returningExec || userExec) &&
            ordinaryReplacement == (caseName == "ordinary-replacement" || caseName == "ordinary-replacement-closed-stderr" ||
                caseName == "ordinary-replacement-inverse-lifetime" || caseName == "ordinary-replacement-capture-refused" || returningExec || userExec) &&
            parserProfile == parser && versionProfile == version &&
            userProfile == userExec &&
            closedStderr == (caseName == "ordinary-replacement-closed-stderr") &&
            inverseLifetime == (caseName == "ordinary-replacement-inverse-lifetime") &&
            (caseName != "ordinary-replacement-capture-refused" || refusalProfile) &&
            (!refusalProfile || (caseName == "ordinary-replacement" || caseName == "ordinary-replacement-capture-refused")) &&
            (!returningExec || returningProfile) && (!returningProfile || (caseName == "ordinary-replacement" || returningExec)) &&
            (!selectedFork || (caseName == "signed" && pathQueries && !ordinaryReplacement)) &&
            std::string(argv[14]) == std::string(payload) + "/runtime/usr/libexec/darling/mldr" &&
            std::string(argv[15]) == std::string(payload) + "/runtime" &&
            std::string(argv[16]) == std::string(payload) + "/images/" + (ordinaryReplacement ? "signed" : caseName),
            "fixed bound loader, runtime and initial image paths");
        require(!getuid() && !geteuid() && !getgid() && !getegid() && !strcmp(argv[8], "1001") && !strcmp(argv[9], "1001"),
            "root startup and fixed ordinary identity");
        const uid_t uid = 1001; const gid_t gid = 1001;
        const auto manifest = digest(argv[4]), image = digest(argv[6]); (void)digest(argv[17]);
        require(strlen(argv[3]) == 32, "exact generation identifier");
        const pid_t supervisor = getppid(), serverPid = getpid();
        const ucred memorySupervisor{supervisor, 0, 0};
#ifdef DARLING_INITIAL_MACHO_NATIVE_SESSION
        constexpr bool nativeSession = true;
#else
        constexpr bool nativeSession = false;
#endif
        FD nativeSnapshot;
        const char* snapshotCarrier = getenv("DARLING_NATIVE_INITIAL_SNAPSHOT_FD");
        if (nativeSession) {
            require(regularRead && ordinaryReplacement && !selectedFork && !selectedChildExec,
                "native session uses ordinary original-child execution");
            require(snapshotCarrier && *snapshotCarrier, "native session requires selected initial snapshot");
            char* end = nullptr; errno = 0;
            const long descriptor = strtol(snapshotCarrier, &end, 10);
            require(!errno && end && !*end && descriptor > 2 && descriptor <= INT32_MAX &&
                std::to_string(descriptor) == snapshotCarrier, "canonical native initial snapshot descriptor");
            nativeSnapshot = FD(static_cast<int>(descriptor));
            okay(mldr_initial_image_validate(nativeSnapshot.fd()), "validate retained native initial snapshot");
            require(unsetenv("DARLING_NATIVE_INITIAL_SNAPSHOT_FD") == 0, "consume native snapshot carrier");
        } else require(!snapshotCarrier, "legacy fixture excludes native session snapshot");
        const int nativeSnapshotDescriptor = nativeSnapshot.fd();
        FD memoryChannel;
        const char* memoryCarrier = getenv("DARLING_INITIAL_MEMORY_OWNER_FD");
        if (regularRead && !nativeSession) {
            require(memoryCarrier && *memoryCarrier, "explicit initial memory owner channel");
            char* end = nullptr; errno = 0;
            const long descriptor = strtol(memoryCarrier, &end, 10);
            require(!errno && end && !*end && descriptor > 2 && descriptor <= INT32_MAX &&
                std::to_string(descriptor) == memoryCarrier, "canonical initial memory owner descriptor");
            memoryChannel = FD(static_cast<int>(descriptor));
            okay(SupervisorTransport::prepareChannel(memoryChannel.fd(), memorySupervisor),
                "prepare exact one-shot supervisor channel before clone");
            require(unsetenv("DARLING_INITIAL_MEMORY_OWNER_FD") == 0, "consume native-only channel carrier");
        } else {
            require(!memoryCarrier, "historical initial profiles have no memory owner channel");
        }
        const int memoryChannelDescriptor = memoryChannel.fd();
        FD replacementMemoryChannel;
        const char* replacementCarrier = getenv("DARLING_REPLACEMENT_MEMORY_OWNER_FD");
        if (replacementCarrier) {
            require(!nativeSession, "native enrollment excludes replacement channel carrier");
            require(regularRead && *replacementCarrier, "replacement capture requires the initial memory owner");
            char* end = nullptr; errno = 0;
            const long descriptor = strtol(replacementCarrier, &end, 10);
            require(!errno && end && !*end && descriptor > 2 && descriptor <= INT32_MAX &&
                descriptor != memoryChannelDescriptor && std::to_string(descriptor) == replacementCarrier,
                "canonical distinct replacement memory owner descriptor");
            replacementMemoryChannel = FD(static_cast<int>(descriptor));
            struct stat initialIdentity{}, replacementIdentity{};
            require(fstat(memoryChannelDescriptor, &initialIdentity) == 0 &&
                fstat(replacementMemoryChannel.fd(), &replacementIdentity) == 0 &&
                (initialIdentity.st_dev != replacementIdentity.st_dev || initialIdentity.st_ino != replacementIdentity.st_ino),
                "replacement capture uses a separate supervisor channel");
            okay(SupervisorTransport::prepareChannel(replacementMemoryChannel.fd(), memorySupervisor),
                "prepare exact replacement supervisor channel before clone");
            require(unsetenv("DARLING_REPLACEMENT_MEMORY_OWNER_FD") == 0,
                "consume native-only replacement channel carrier");
        }
        const int replacementMemoryChannelDescriptor = replacementMemoryChannel.fd();
        std::vector<int> selectedDescriptors;
        for (const char* key : {"DARLING_SELECTED_FORK_INITIAL_MEMORY_OWNER_FD",
                                "DARLING_SELECTED_FORK_REPLACEMENT_MEMORY_OWNER_FD"}) {
            const char* carrier = getenv(key);
            require(selectedFork == (carrier && *carrier), "selected fork channel selection differs from bound case");
            if (selectedFork) {
                char* end = nullptr; errno = 0;
                const long descriptor = strtol(carrier, &end, 10);
                require(!errno && end && !*end && descriptor > 2 && descriptor <= INT32_MAX &&
                    std::to_string(descriptor) == carrier, "canonical selected fork channel descriptor");
                const int flags = fcntl(static_cast<int>(descriptor), F_GETFD);
                require(flags >= 0 && fcntl(static_cast<int>(descriptor), F_SETFD, flags | FD_CLOEXEC) == 0,
                    "selected fork channel returns to close-on-exec after startup inheritance");
                selectedDescriptors.push_back(static_cast<int>(descriptor));
            }
        }
        require(!selectedFork || (selectedDescriptors[0] != selectedDescriptors[1] &&
            getenv("DARLING_TEST_SELECTED_FORK_CHANNELS") &&
            !strcmp(getenv("DARLING_TEST_SELECTED_FORK_CHANNELS"), "1")),
            "selected fork channels require explicit fixture marker");
        require(!ordinaryReplacement || nativeSession || replacementMemoryChannelDescriptor >= 0,
            "explicit ordinary replacement has its independently supervised memory channel");
        auto initialDescriptors = std::vector<int>{0, 1, 2};
        if (regularRead && !nativeSession) initialDescriptors.push_back(memoryChannelDescriptor);
        if (nativeSession) initialDescriptors.push_back(nativeSnapshotDescriptor);
        if (replacementMemoryChannelDescriptor >= 0) initialDescriptors.push_back(replacementMemoryChannelDescriptor);
        initialDescriptors.insert(initialDescriptors.end(), selectedDescriptors.begin(), selectedDescriptors.end());
        std::sort(initialDescriptors.begin(), initialDescriptors.end());
        require(setgroups(1, &gid) == 0 && prctl(PR_SET_PDEATHSIG, SIGKILL) == 0 && getppid() == supervisor &&
            prctl(PR_SET_DUMPABLE, 0) == 0 && descriptors() == initialDescriptors, "single-threaded confined startup");
        auto directories = prefixDirectories(argv[11], argv[12], uid, gid);
        const std::vector<int> directoryFds{directories.installedLower()->descriptor(), directories.assembledPrefix()->descriptor()};
        int pair[2]; require(socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, pair) == 0, "original child control socket");
        pid_t childPid = syscall(SYS_clone, CLONE_NEWPID | SIGCHLD, nullptr, nullptr, nullptr, 0);
        require(childPid >= 0, "clone original selected startup child");
        if (!childPid) {
            close(pair[0]); directories.reset(); memoryChannel = FD(); replacementMemoryChannel = FD();
            child(pair[1], argv, uid, gid, pipeStreams, regularRead, directoryDescriptions, directoryEnumeration,
                pathQueries, ordinaryReplacement, closedStderr, returningExec, userExec, parser, version,
                selectedDescriptors, nativeSnapshotDescriptor);
        }
        close(pair[1]); nativeSnapshot = FD(); expectByte(pair[0], 'R');
        auto memoryChannelReceipt = regularRead && !nativeSession ?
            ",\"memory_owner_channel_fds\":[" + std::to_string(memoryChannelDescriptor) + ']' : std::string();
        if (replacementMemoryChannelDescriptor >= 0)
            memoryChannelReceipt += ",\"replacement_memory_owner_channel_fds\":[" +
                std::to_string(replacementMemoryChannelDescriptor) + ']';
        if (selectedFork)
            memoryChannelReceipt += ",\"selected_fork_channel_fds\":" + jsonNumbers(selectedDescriptors);
        if (nativeSession)
            memoryChannelReceipt += ",\"native_initial_snapshot_fd\":" + std::to_string(nativeSnapshotDescriptor);
        printf("{\"phase\":\"instance\",\"host_pid\":%d,\"launchd_pid\":%d,\"native_client_pid\":%d,\"launchd_waiting\":true,\"protocol_fds\":[%d],\"child_control_fd\":%d,\"startup_directory_fds\":%s,\"real_startup_directories\":true,\"prefix_writable_overlay\":true,\"prefix_native_uid\":%u,\"prefix_native_gid\":%u,\"prefix_native_mode\":448%s}\n",
            serverPid, childPid, childPid, pair[0], pair[1], jsonNumbers(directoryFds).c_str(), uid, gid, memoryChannelReceipt.c_str());
        fflush(stdout); expectByte(STDIN_FILENO, 'M');
        auto before = descriptors();
        StartupComposefsChild childGuard;
        okay(StartupComposefsChild::adopt(childPid, pair[0], childGuard), "retain original selected child pidfd");
        auto guardFds = added(descriptors(), before); require(guardFds.size() == 1, "one startup guard pidfd");
        before = descriptors();
        StartupComposefsRequest request;
        okay(StartupComposefsRequest::installedSelection(argv[10], uid, gid, {gid}, request), "actual installed selection request");
        StartupComposefsGeneration prepared;
        okay(StartupComposefsCoordinator::prepare(std::move(request), childGuard, prepared), "actual helper capture and native drop");
        ordinaryIdentity(uid, gid, false);
        require(prctl(PR_SET_PDEATHSIG, SIGKILL) == 0 && getppid() == supervisor, "ordinary Server parent lifetime");
        const ComposefsGeneration* selected = nullptr; okay(prepared.get(selected), "completed selected owner");
        require(selected && selected->identifier() == argv[3] && selected->manifestDigest() == manifest && selected->imageVerityDigest() == image,
            "selected image and declaration binding");
        auto rootFds = added(descriptors(), before);
        require(rootFds.size() == 1 && fcntl(rootFds[0], F_GETFD) & FD_CLOEXEC && numbers("/proc/self/task").size() == 1,
            "single thread and exact retained selected backing root");
        StartupPipePeers pipePeers;
        std::vector<int> pipeFds;
        if (pipeStreams) {
            before = descriptors();
            okay(childGuard.preparePipeStreams(pipePeers), "handoff startup-owned streams before first check-in");
            pipeFds = pipeInventory(added(descriptors(), before), pipePeers);
        }
        std::vector<int> nullFds;
        if (ordinaryReplacement) {
            before = descriptors();
            okay(childGuard.prepareNullDevice(), "capture private selected null resource after native drop");
            nullFds = added(descriptors(), before);
            require(nullFds.size() == 1 && nullFds[0] > 2, "single private native null resource");
            struct stat metadata{};
            const int nativeFlags = fcntl(nullFds[0], F_GETFL);
            const int descriptorFlags = fcntl(nullFds[0], F_GETFD);
            require(fstat(nullFds[0], &metadata) == 0 && S_ISCHR(metadata.st_mode) &&
                major(metadata.st_rdev) == 1 && minor(metadata.st_rdev) == 3 &&
                nativeFlags >= 0 && (nativeFlags & (O_PATH | O_ACCMODE)) == O_RDWR &&
                descriptorFlags >= 0 && (descriptorFlags & FD_CLOEXEC),
                "exact private native null resource inventory");
        }
        if (regularRead && !nativeSession) {
#ifdef DARLING_INITIAL_MACHO_PAIRED_MEMORY
            constexpr auto memoryMode = SupervisorMemoryMode::IndependentReadWrite;
#else
            constexpr auto memoryMode = SupervisorMemoryMode::WriteOnly;
#endif
            okay(childGuard.prepareImageMemory(std::move(memoryChannel), memorySupervisor, memoryMode),
                "adopt original child's one-shot initial image memory owner");
        }
        if (replacementMemoryChannelDescriptor >= 0) {
            okay(childGuard.prepareReplacementImageMemory(std::move(replacementMemoryChannel), memorySupervisor,
                    ordinaryReplacement || selectedChildExec, ordinaryReplacement || selectedChildExec),
                "adopt original child's replacement image memory owner");
            // The optional replacement route must name the same packaged
            // loader retained by its independent supervisor. Configure the
            // native loader before Server starts any threads, preserving the
            // independent installation resource locations.
            Config::setMldrPath(argv[14]);
        }
        if (nativeSession) {
            before = descriptors();
            okay(childGuard.prepareExecutionSupervisor(prepared, SupervisorMemoryMode::IndependentReadWrite, true),
                "enroll ordinary child with independent native supervisor");
            const auto nativeChannels = added(descriptors(), before);
            require(nativeChannels.size() == 2, "native enrollment retains exactly two channels");
            for (int descriptor : nativeChannels) {
                struct stat info{}; require(fstat(descriptor, &info) == 0 && S_ISSOCK(info.st_mode),
                    "native enrollment inventory consists of sockets");
            }
            memoryChannelReceipt += ",\"native_memory_channel_fds\":" + jsonNumbers(nativeChannels) +
                ",\"native_supervisor_session\":true,\"native_standard_escrow\":true";
            Config::setMldrPath(argv[14]);
        }
        dserver_system_config_t config{}; config.version = DSERVER_SYSTEM_CONFIG_VERSION; config.size = sizeof(config);
        config.present = DSERVER_SYSTEM_CONFIG_HAS_CODE_SIGNING_POLICY; config.code_signing_policy = dserver_code_signing_policy_enforce;
        bool first = false; okay(SystemConfig::sharedInstance().apply(config, first), "install signing enforcement before Process construction");
        require(first && SystemConfig::sharedInstance().current().generation == 1, "first and only signing configuration");
        before = descriptors(); signal(SIGPIPE, SIG_IGN); Message::initializeServerCredentials();
        auto* server = new Server(argv[12], std::move(directories), {}, std::move(prepared), &childGuard);
        require(!prepared && server->startupFilesystem().source() == StartupFilesystem::Source::Composefs, "actual Server consumes selected startup owner");
        std::vector<int> processFds, namespaceFds, serverFds;
        for (int fd : added(descriptors(), before)) {
            const auto target = descriptorTarget(fd);
            if (target == "anon_inode:[pidfd]") processFds.push_back(fd);
            else if (target.rfind("mnt:[", 0) == 0) namespaceFds.push_back(fd);
            else serverFds.push_back(fd);
        }
        require(processFds.size() == 1 && namespaceFds.size() == 1 && serverFds.size() == 4,
            "exact actual Server startup closure including namespace reservation");
        require(fcntl(namespaceFds[0], F_GETFD) & FD_CLOEXEC, "namespace reservation is close-on-exec");
        const auto pipeReceipt = pipeStreams ? ",\"startup_pipe_fds\":" + jsonNumbers(pipeFds) : std::string();
        const auto nullReceipt = ordinaryReplacement ? ",\"startup_null_fds\":" + jsonNumbers(nullFds) : std::string();
        printf("{\"ready\":true,\"phase\":\"server-ready\",\"host_pid\":%d,\"root_fd\":%d,\"root_fds\":%s,\"retained_descriptors\":1,\"dumpable\":0,\"native_transition\":true,\"startup_owner\":true,\"typed_handoff_completed\":true,\"startup_owner_consumed\":true,\"startup_coordinator_joined\":true,\"installed_selector_joined\":true,\"selector_invoked\":true,\"strict_helper_policy_enforced\":true,\"launchd_pid\":%d,\"native_client_pid\":%d,\"launchd_waiting\":true,\"protocol_fds\":[%d],\"startup_directory_fds\":%s,\"child_guard_fds\":%s,\"startup_process_fds\":%s,\"namespace_reservation_fds\":%s,\"namespace_reservation_held\":true,\"server_fds\":%s,\"single_native_thread_before_owner\":true,\"source_mode\":\"composefs\",\"prefix_writable_overlay\":true,\"prefix_native_uid\":%u,\"prefix_native_gid\":%u,\"prefix_native_mode\":448%s%s%s}\n",
            serverPid, rootFds[0], jsonNumbers(rootFds).c_str(), childPid, childPid, pair[0], jsonNumbers(directoryFds).c_str(),
            jsonNumbers(guardFds).c_str(), jsonNumbers(processFds).c_str(), jsonNumbers(namespaceFds).c_str(), jsonNumbers(serverFds).c_str(), uid, gid, pipeReceipt.c_str(), memoryChannelReceipt.c_str(), nullReceipt.c_str());
        fflush(stdout); expectByte(STDIN_FILENO, 'G');
        if (pipeStreams) {
            writeAll(pipePeers.input.fd(), streamInput, strlen(streamInput));
            if (!ordinaryReplacement) pipePeers.input = FD();
            for (int descriptor : {pipePeers.output.fd(), pipePeers.error.fd()}) {
                const int flags = fcntl(descriptor, F_GETFL);
                require(flags >= 0 && fcntl(descriptor, F_SETFL, flags | O_NONBLOCK) == 0, "nonblocking supervisor stream collection");
            }
        }
        if (regularRead && (caseName == "unsigned" || caseName == "tampered"))
            require(NativeSubmissionObserver::armInitialReplyGate(childPid),
                "arm one-shot native fixture gate before the original child is released");
        okay(childGuard.allowReady(), "release original child only after actual Server readiness");
        if (ordinaryReplacement) {
            printf("{\"phase\":\"startup-released\",\"host_pid\":%d,\"child_pid\":%d}\n", serverPid, childPid);
            fflush(stdout);
            expectByte(STDIN_FILENO, 'H');
            const char execute = 'H';
            require(send(pair[0], &execute, 1, MSG_NOSIGNAL) == 1, "release fixture execution after native startup checks");
        }
        std::thread(observe, server, childPid, pair[0], caseName, pipeStreams, regularRead,
            ordinaryReplacement, closedStderr, contextLifecycle, inverseLifetime, refusalProfile, returningExec,
            selectedChildExec,
            std::move(pipePeers)).detach();
        for (int descriptor : selectedDescriptors)
            require(close(descriptor) == 0, "retire Server copy of selected child channel");
        server->start(); throw std::runtime_error("actual Server loop returned");
    } catch (const std::exception& error) {
        fprintf(stderr, "FAIL initial Mach-O startup: %s (errno=%d)\n", error.what(), errno); return 1;
    }
}
