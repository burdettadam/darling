// SPDX-License-Identifier: GPL-3.0-or-later
// Fixture-only bridge. One owning native worker performs every wait and reply.
#include <darlingserver/external-supervisor.hpp>
#include <darlingserver/supervisor-endpoint.hpp>
#include <darlingserver/supervisor-issued-standards.hpp>
#include "supervisor-initial-image.hpp"
#include <charconv>
#include <cstring>
#include <cstdlib>
#include <sstream>
#include <signal.h>
#include <pthread.h>
#include <poll.h>
#include <sys/mount.h>
#include <sys/statvfs.h>
using namespace DarlingServer;
using Observer = NativeExecGenerationObserver;
using Protocol = SupervisorStandardProtocol;
namespace {
int outcome(NativeWorkOutcome value) {
    return value.error ? value.error : value.stop == NativeWorkStop::TimedOut ? -ETIMEDOUT :
        value.stop == NativeWorkStop::Cancelled ? -ECANCELED : 0;
}
FD alias(int fd) { return FD(fcntl(fd, F_DUPFD_CLOEXEC, 20)); }
FD pin(pid_t pid) { return FD(static_cast<int>(syscall(SYS_pidfd_open, pid, 0))); }
int digest(const char* text, SupervisorInitialImage::Digest& value) {
    if (!text || strlen(text) != 64) return -EINVAL;
    for (size_t i = 0; i < value.size(); ++i) {
        unsigned byte = 0;
        auto parsed = std::from_chars(text + 2*i, text + 2*i+2, byte, 16);
        if (parsed.ec != std::errc{} || parsed.ptr != text + 2*i+2) return -EINVAL;
        value[i] = static_cast<uint8_t>(byte);
    }
    return 0;
}
struct Capture { SupervisorCaptureBinding binding{}; Observer::HeldObservation held{}; struct stat memory{}; };
struct Sample { Protocol::Response packet{}; Observer::HeldObservation held{}; };
struct Escrow { SupervisorIssuedStandards::Frame packet{}; Observer::HeldObservation held{}; };
// The fixture selects both executables before it starts the actor. Process
// IDs supplied later cannot choose or replace either reference image.
struct LaunchImage {
    FD file;
    struct stat selected{};
    std::string path;

    int fd() const { return file.fd(); }
    static bool admitted(const struct stat& info) {
        return S_ISREG(info.st_mode) && !info.st_uid && !info.st_gid &&
            info.st_size > 0 && (info.st_mode & 0111) && !(info.st_mode & 07022);
    }
    int retain(const char* name) {
        if (!name) return -EINVAL;
        path = name;
        file = FD(open(name, O_PATH | O_CLOEXEC | O_NOFOLLOW));
        if (file.fd() < 0 || fstat(file.fd(), &selected)) return -errno;
        return admitted(selected) ? 0 : -EPERM;
    }
    int recheck() const {
        struct stat current{}, held{};
        if (fstat(file.fd(), &held) || lstat(path.c_str(), &current)) return -errno;
        if (current.st_dev != selected.st_dev || current.st_ino != selected.st_ino ||
                held.st_size != selected.st_size ||
                held.st_mtim.tv_sec != selected.st_mtim.tv_sec || held.st_mtim.tv_nsec != selected.st_mtim.tv_nsec ||
                held.st_ctim.tv_sec != selected.st_ctim.tv_sec || held.st_ctim.tv_nsec != selected.st_ctim.tv_nsec)
            return -ESTALE;
        return admitted(current) && admitted(held) ? 0 : -EPERM;
    }
};
struct Context {
    const pid_t pid = getpid(), tid = static_cast<pid_t>(syscall(SYS_gettid));
    uid_t uid; gid_t gid; pid_t parent = -1, child = -1;
    int phase = 0, hookError = 0, detachStatus = 0;
    FD directory, listener, parentPin, childPin, procRoot;
    LaunchImage server, loader;
    SupervisorInitialImage::Digest manifest{};
    struct stat node{}, snapshotStat{}, bootstrap[2]{};
    bool detached = false, enrolled = false, failureObserved = false;
    std::string loaderHash;
    std::optional<SupervisorInitialImage> snapshot;
    std::optional<ExternalSupervisor> session;
    std::unique_ptr<Observer> observer;
    Observer::Generation resumed, held;
    Observer::HeldObservation events[2]{};
    Capture captures[2]{}; Sample samples[2]{};
    Escrow escrow{}; unsigned escrowCount = 0;
    unsigned eventCount = 0, captureCount = 0, sampleCount = 0;
    Observer::ExecFailure failure{};
    SupervisorCaptureBinding binding{};
    sigset_t originalMask{};
    bool originalMaskValid = false;
    Context(uid_t u, gid_t g): uid(u), gid(g) {
        originalMaskValid = pthread_sigmask(SIG_SETMASK, nullptr, &originalMask) == 0;
    }
    int owner() const { return getpid() == pid && syscall(SYS_gettid) == tid ? 0 : -EPERM; }
    NativeWorkContext budget() const {
        return NativeWorkContext{}.withDeadline(NativeWorkContext::Clock::now() + std::chrono::seconds(15));
    }
    int input(int fd) const {
        auto context = budget();
        for (;;) {
            if (int error = outcome(context.checkpoint())) return error;
            pollfd wait[]{{fd, POLLIN, 0}, {parentPin.fd(), POLLIN, 0}, {childPin.fd(), POLLIN, 0}};
            int count = poll(wait, 3, context.pollTimeoutMilliseconds());
            if (count < 0) { if (errno == EINTR) continue; return -errno; }
            if (wait[1].revents || wait[2].revents) return -ESRCH;
            if (wait[0].revents & POLLIN) return 0;
            if (wait[0].revents) return -EPIPE;
        }
    }
};
int privateProc(Context& c) {
    char path[] = "/run/darling/.native-proc-XXXXXX";
    if (!mkdtemp(path)) return -errno;
    if (mount("proc", path, "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, nullptr)) {
        const int error = -errno; rmdir(path); return error;
    }
    FD root(open(path, O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    int error = root.fd() < 0 ? -errno : Observer::validateProcRoot(root.fd());
    struct statvfs flags{};
    if (!error && fstatvfs(root.fd(), &flags)) error = -errno;
    constexpr auto required = ST_NOSUID | ST_NODEV | ST_NOEXEC;
    if (!error && ((flags.f_flag & required) != required || (flags.f_flag & ST_RDONLY))) error = -EPERM;
    if (umount2(path, MNT_DETACH)) return -errno;
    if (rmdir(path)) return -errno;
    if (error) return error;
    if (int detachedError = Observer::validateProcRoot(root.fd())) return detachedError;
    c.procRoot = std::move(root);
    return 0;
}
thread_local Context* observing = nullptr;
struct Observe { explicit Observe(Context& c) { observing = &c; } ~Observe() { observing = nullptr; } };
template<class F> int invoke(void* handle, F function) noexcept {
    if (!handle) return -EINVAL;
    auto& c = *static_cast<Context*>(handle);
    if (int error = c.owner()) return error;
    try { return function(c); } catch (const std::bad_alloc&) { return -ENOMEM; } catch (...) { return -EIO; }
}
}
extern "C" ssize_t __real_sendmsg(int, const msghdr*, int);
extern "C" ssize_t __wrap_sendmsg(int socket, const msghdr* message, int flags) {
    const ssize_t result = __real_sendmsg(socket, message, flags);
    auto* c = observing;
    if (!c || result < 0 || message->msg_iovlen != 1 ||
            result != static_cast<ssize_t>(message->msg_iov[0].iov_len)) return result;
    const auto length = message->msg_iov[0].iov_len;
    const void* bytes = message->msg_iov[0].iov_base;
    uint32_t format = 0;
    if (length >= sizeof(format)) memcpy(&format, bytes, sizeof(format));
    int rights[2]{-1,-1}; unsigned rightsCount = 0;
    for (auto* header = CMSG_FIRSTHDR(const_cast<msghdr*>(message)); header;
            header = CMSG_NXTHDR(const_cast<msghdr*>(message), header)) {
        if (header->cmsg_level != SOL_SOCKET || header->cmsg_type != SCM_RIGHTS) continue;
        const size_t count = (header->cmsg_len - CMSG_LEN(0)) / sizeof(int);
        for (size_t i = 0; i < count && rightsCount < 2; ++i)
            memcpy(&rights[rightsCount++], CMSG_DATA(header) + i*sizeof(int), sizeof(int));
    }
    if (format == 4 && rightsCount == 2) {
        for (unsigned i = 0; i < 2; ++i) if (fstat(rights[i], &c->bootstrap[i])) c->hookError = -errno;
        c->enrolled = !c->hookError;
    } else if (format == 5 && length == sizeof(SupervisorMemoryProtocol::Pair) && c->captureCount < 2) {
        auto& record = c->captures[c->captureCount];
        record.binding = static_cast<const SupervisorMemoryProtocol::Pair*>(bytes)->image;
        if (rightsCount != 2) c->hookError = -EPROTO;
        else if (fstat(rights[0], &record.memory)) c->hookError = -errno;
        else if (int error = c->observer->heldObservation(record.held)) c->hookError = error;
        else ++c->captureCount;
    } else if (le32toh(format) == 3 && length == sizeof(Protocol::Response) && c->sampleCount < 2) {
        auto& record = c->samples[c->sampleCount];
        memcpy(&record.packet, bytes, sizeof(record.packet));
        if (int error = c->observer->heldObservation(record.held)) c->hookError = error;
        else ++c->sampleCount;
    } else if (le32toh(format) == 6 && length == sizeof(SupervisorIssuedStandards::Frame)) {
        if (c->escrowCount || rightsCount) c->hookError = -EPROTO;
        else {
            memcpy(&c->escrow.packet, bytes, sizeof(c->escrow.packet));
            if (int error = c->observer->heldObservation(c->escrow.held)) c->hookError = error;
            else ++c->escrowCount;
        }
    }
    return result;
}
extern "C" int nmg_create(const char* source, const char* hash, uint32_t uid, uint32_t gid, void** output) noexcept {
    if (!output || *output || !source || !uid || !gid || geteuid()) return -EINVAL;
    try {
        SupervisorInitialImage::Digest expected{};
        if (int error = digest(hash, expected)) return error;
        auto c = std::make_unique<Context>(uid, gid);
        FD selected(open(source, O_RDONLY | O_CLOEXEC | O_NOFOLLOW));
        if (selected.fd() < 0) return -errno;
        if (int error = SupervisorInitialImage::prepare(selected.fd(), expected, c->snapshot)) return error;
        if (fstat(c->snapshot->descriptor(), &c->snapshotStat)) return -errno;
        if (mkdir("/run/darling", 0755) && errno != EEXIST) return -errno;
        if (int error = SupervisorEndpoint::runtimeDirectory(c->directory)) return error;
        if (int error = privateProc(*c)) return error;
        if (int error = SupervisorEndpoint::listenNative(gid, c->listener)) return error;
        if (fstatat(c->directory.fd(), SupervisorEndpoint::socketName, &c->node, AT_SYMLINK_NOFOLLOW)) return -errno;
        *output = c.release();
        return 0;
    } catch (const std::bad_alloc&) { return -ENOMEM; } catch (...) { return -EIO; }
}
extern "C" int nmg_snapshot_fd(void* handle) noexcept {
    return invoke(handle, [](Context& c) { return c.snapshot->descriptor(); });
}
extern "C" int nmg_pin_launch(void* handle, const char* server, const char* manifest,
        const char* loader, const char* loaderHash) noexcept {
    return invoke(handle, [&](Context& c) {
        if (c.phase || c.loader.file) return -EINVAL;
        LaunchImage actor, retained;
        if (int error = actor.retain(server)) return error;
        if (int error = retained.retain(loader)) return error;
        if (int error = digest(manifest, c.manifest)) return error;
        SupervisorInitialImage::Digest expected{};
        if (int error = digest(loaderHash, expected)) return error;
        FD readable(open(loader, O_RDONLY | O_CLOEXEC | O_NOFOLLOW));
        if (readable.fd() < 0) return -errno;
        std::optional<SupervisorInitialImage> checked;
        if (int error = SupervisorInitialImage::prepare(readable.fd(), expected, checked)) return error;
        struct stat original{};
        if (fstat(readable.fd(), &original)) return -errno;
        if (original.st_dev != retained.selected.st_dev || original.st_ino != retained.selected.st_ino) return -ESTALE;
        c.loaderHash = loaderHash;
        c.server = std::move(actor);
        c.loader = std::move(retained);
        return 0;
    });
}
extern "C" int nmg_bind_pinned(void* handle, int parent, int child) noexcept {
    return invoke(handle, [&](Context& c) {
        if (c.phase || parent <= 0 || child <= 0 || parent == child) return -EINVAL;
        if (!c.loader.file || !c.server.file) return -ESTALE;
        c.phase = -1;
        if (int error = c.server.recheck()) return error;
        if (int error = c.loader.recheck()) return error;
        c.parentPin = pin(parent); if (c.parentPin.fd() < 0) return -errno;
        c.childPin = pin(child); if (c.childPin.fd() < 0) return -errno;
        FD userNamespace(open("/proc/self/ns/user", O_RDONLY | O_CLOEXEC));
        if (userNamespace.fd() < 0) return -errno;
        ExternalSupervisor::MemoryLaunch memory{{c.uid, c.gid, {c.gid}, std::move(userNamespace), alias(c.procRoot.fd())},
            alias(c.snapshot->descriptor()), mldr_initial_image_validate, true};
        SupervisorEnrollment enrollment{};
        enrollment.nativeProcess = child;
        enrollment.manifest = c.manifest;
        c.session.emplace(ucred{parent, c.uid, c.gid}, enrollment, alias(c.parentPin.fd()),
            alias(c.childPin.fd()), alias(c.server.fd()), std::nullopt, alias(c.loader.fd()),
            std::optional<ExternalSupervisor::MemoryLaunch>(std::move(memory)));
        if (int error = c.session->status()) { c.session.reset(); return error; }
        c.parent = parent; c.child = child; c.phase = 1;
        return 0;
    });
}
extern "C" int nmg_enroll(void* handle) noexcept {
    return invoke(handle, [](Context& c) {
        if (c.phase != 1) return -EINVAL;
        c.phase = -1;
        Observe observation(c);
        FD listener = std::move(c.listener);
        if (int error = c.session->acceptEnrollment(listener.fd(), c.budget())) return error;
        if (c.hookError) return c.hookError;
        if (!c.enrolled) return -ENOMSG;
        c.phase = 2; return 0;
    });
}
extern "C" int nmg_prepare(void* handle) noexcept {
    return invoke(handle, [](Context& c) {
        if (c.phase != 2) return -EINVAL;
        c.phase = -1;
        if (int error = c.session->prepareMemoryObserver(c.observer)) return error;
        c.phase = 3; return 0;
    });
}
extern "C" int nmg_initial(void* handle) noexcept {
    return invoke(handle, [](Context& c) {
        if (c.phase != 3) return -EINVAL;
        // Once an operation can consume events or publish rights it is spent,
        // including every failure path. State and close remain available.
        c.phase = -1;
        if (c.eventCount >= 2) return -EOVERFLOW;
        Observer::Generation event;
        if (int error = outcome(c.observer->waitExec(c.budget(), c.loader.fd(), event))) return error;
        if (int error = c.observer->heldObservation(c.events[c.eventCount])) return error;
        ++c.eventCount;
        if (int error = c.observer->resume(event)) return error;
        c.resumed = event;
        if (int error = c.input(c.session->initial())) return error;
        if (int error = outcome(c.observer->hold(c.budget(), c.resumed, c.loader.fd(), c.held))) return error;
        Observe observation(c);
        if (int error = c.session->respondInitialMemory(*c.observer, c.held, c.binding, c.budget())) return error;
        if (c.hookError) return c.hookError;
        if (c.captureCount != 1) return -ENOMSG;
        if (int error = c.observer->resume(c.held)) return error;
        c.resumed = c.held; c.phase = 4; return 0;
    });
}
extern "C" int nmg_hold_failure(void* handle) noexcept {
    return invoke(handle, [](Context& c) {
        if (c.phase != 4) return -EINVAL;
        c.phase = -1;
        if (int error = outcome(c.observer->hold(c.budget(), c.resumed, c.loader.fd(), c.held))) return error;
        c.phase = 5; return 0;
    });
}
extern "C" int nmg_exec_failure(void* handle) noexcept {
    return invoke(handle, [](Context& c) {
        if (c.phase != 5) return -EINVAL;
        c.phase = -1;
        Observer::Generation after;
        if (int error = outcome(c.observer->waitExecFailure(c.budget(), c.held, c.loader.fd(), E2BIG, c.failure, after))) return error;
        c.failureObserved = true;
        if (int error = c.observer->resume(after)) return error;
        c.resumed = after; c.phase = 6; return 0;
    });
}
extern "C" int nmg_replacement(void* handle) noexcept {
    return invoke(handle, [](Context& c) {
        if (c.phase != 4 && c.phase != 6) return -EINVAL;
        c.phase = -1;
        if (c.eventCount >= 2) return -EOVERFLOW;
        Observer::Generation event;
        if (int error = outcome(c.observer->waitExec(c.budget(), c.loader.fd(), event))) return error;
        if (int error = c.observer->heldObservation(c.events[c.eventCount])) return error;
        ++c.eventCount;
        if (int error = c.observer->resume(event)) return error;
        c.resumed = event;
        if (int error = c.input(c.session->replacement())) return error;
        if (int error = outcome(c.observer->hold(c.budget(), c.resumed, c.loader.fd(), c.held))) return error;
        Observe observation(c);
        if (int error = c.session->respondReplacementMemory(*c.observer, c.held, c.binding, c.budget())) return error;
        if (c.hookError) return c.hookError;
        if (c.captureCount != 2) return -ENOMSG;
        if (int error = c.observer->resume(c.held)) return error;
        c.resumed = c.held;
        if (int error = c.input(c.session->replacement())) return error;
        Protocol::Request request{};
        const ssize_t length = recv(c.session->replacement(), &request, sizeof(request),
            MSG_PEEK | MSG_DONTWAIT | MSG_TRUNC);
        if (length < 0) return -errno;
        if (length != static_cast<ssize_t>(sizeof(request))) return -EPROTO;
        Protocol::Binding admit{le32toh(request.format), static_cast<int32_t>(le32toh(request.nativeProcess)),
            le64toh(request.processIdentity), le64toh(request.imageSequence), le64toh(request.attempt),
            le32toh(request.phase), le32toh(request.reserved)};
        if (!Protocol::validBinding(admit) || admit.phase != dserver_exec_startup_admit) return -EPROTO;
        Observer::Generation confirm;
        if (int error = c.session->respondStandardsWithObserver(*c.observer, c.resumed, admit,
                ExternalSupervisor::StandardMode::PreserveExisting, c.budget(), nullptr, &confirm)) return error;
        if (c.hookError) return c.hookError;
        if (c.sampleCount != 2 || c.escrowCount != 1) return -ENOMSG;
        c.session.reset();
        if (int error = outcome(c.observer->detach(c.budget(), confirm, c.loader.fd(), c.detachStatus))) return error;
        c.detached = true; c.phase = 7; return 0;
    });
}
extern "C" int nmg_state(void* handle, void* buffer, size_t capacity) noexcept {
    return invoke(handle, [&](Context& c) {
        if (!buffer || !capacity) return -EINVAL;
        std::ostringstream s;
        s << "{\"pid\":" << c.pid << ",\"tid\":" << c.tid << ",\"actor_pid\":" << c.parent
          << ",\"child_pid\":" << c.child << ",\"phase\":" << c.phase
          << ",\"source_identity\":[" << c.loader.selected.st_dev << ',' << c.loader.selected.st_ino
          << "],\"source_executable\":{\"bytes\":" << c.loader.selected.st_size << ",\"sha256\":\"" << c.loaderHash
          << "\"},\"snapshot_identity\":[" << c.snapshotStat.st_dev << ',' << c.snapshotStat.st_ino << "],\"bootstrap\":[";
        if (c.enrolled) for (unsigned i = 0; i < 2; ++i) {
            if (i) s << ',';
            s << "{\"device\":" << c.bootstrap[i].st_dev << ",\"inode\":" << c.bootstrap[i].st_ino << '}';
        }
        s << "],\"events\":[";
        for (unsigned i = 0; i < c.eventCount; ++i) {
            if (i) s << ',';
            const auto& e = c.events[i];
            s << "{\"generation\":" << e.generation << ",\"child_pid\":" << e.child
              << ",\"former_tid\":" << e.formerThread << ",\"wait_status\":" << e.waitStatus << '}';
        }
        s << "],\"captures\":[";
        for (unsigned i = 0; i < c.captureCount; ++i) {
            if (i) s << ',';
            const auto& r = c.captures[i];
            s << "{\"format\":" << r.binding.format << ",\"child_pid\":" << r.binding.nativeProcess
              << ",\"process_identity\":" << r.binding.processIdentity << ",\"image_sequence\":" << r.binding.imageSequence
              << ",\"generation\":" << r.held.generation << ",\"wait_status\":" << r.held.waitStatus
              << ",\"memory_identity\":[" << r.memory.st_dev << ',' << r.memory.st_ino << "]}";
        }
        s << "],\"samples\":[";
        for (unsigned i = 0; i < c.sampleCount; ++i) {
            if (i) s << ',';
            const auto& r = c.samples[i]; const auto& b = r.packet.echo;
            s << "{\"format\":" << le32toh(b.format) << ",\"child_pid\":" << le32toh(b.nativeProcess)
              << ",\"process_identity\":" << le64toh(b.processIdentity) << ",\"image_sequence\":" << le64toh(b.imageSequence)
              << ",\"attempt\":" << le64toh(b.attempt) << ",\"phase\":" << le32toh(b.phase)
              << ",\"generation\":" << r.held.generation << ",\"wait_status\":" << r.held.waitStatus << ",\"slots\":[";
            for (unsigned j = 0; j < 3; ++j) {
                if (j) s << ',';
                const auto& v = r.packet.slots[j];
                s << "{\"present\":" << le32toh(v.present) << ",\"descriptor_flags\":" << le32toh(v.descriptorFlags)
                  << ",\"status_flags\":" << le32toh(v.statusFlags) << ",\"mode\":" << le32toh(v.mode)
                  << ",\"device\":" << le64toh(v.device) << ",\"inode\":" << le64toh(v.inode)
                  << ",\"rdev\":" << le64toh(v.specialDevice) << '}';
            }
            s << "]}";
        }
        s << "],\"escrows\":[";
        if (c.escrowCount) {
            const auto& r = c.escrow; const auto& b = r.packet;
            s << "{\"format\":" << le32toh(b.format) << ",\"child_pid\":" << le32toh(b.nativeProcess)
              << ",\"process_identity\":" << le64toh(b.processIdentity) << ",\"image_sequence\":" << le64toh(b.imageSequence)
              << ",\"attempt\":" << le64toh(b.attempt) << ",\"plan_kind\":" << le32toh(b.planKind)
              << ",\"open_mask\":" << le32toh(b.openMask) << ",\"generation\":" << r.held.generation
              << ",\"wait_status\":" << r.held.waitStatus << '}';
        }
        s << "],\"failure\":";
        if (!c.failureObserved) s << "null";
        else {
            const auto& f = c.failure;
            s << "{\"generation\":" << f.generation << ",\"audit_arch\":" << f.auditArch
              << ",\"syscall_number\":" << f.syscallNumber << ",\"expected_errno\":" << f.expectedErrno
              << ",\"stops_observed\":" << f.stops << ",\"initial_unpaired_exit\":" << (f.initialUnpairedExit ? "true" : "false")
              << ",\"arm\":{\"wait_status\":" << f.armStatus << ",\"seconds\":5,\"max_stops\":128}"
              << ",\"entry\":{\"wait_status\":" << f.entryStatus << ",\"stop_index\":" << f.entryIndex
              << ",\"audit_arch\":" << f.auditArch << ",\"syscall_number\":" << f.syscallNumber << '}'
              << ",\"exit\":{\"wait_status\":" << f.exitStatus << ",\"stop_index\":" << f.exitIndex
              << ",\"audit_arch\":" << f.auditArch << ",\"return_value\":" << f.returnValue
              << ",\"is_error\":" << (f.isError ? "true" : "false") << "}}";
        }
        s << ",\"detach\":";
        if (!c.detached) s << "null";
        else s << "{\"child_pid\":" << c.child << ",\"generation\":" << c.samples[1].held.generation
               << ",\"phase\":3,\"wait_status\":" << c.detachStatus << ",\"result\":0}";
        sigset_t now{};
        bool same = c.originalMaskValid && pthread_sigmask(SIG_SETMASK, nullptr, &now) == 0;
        for (int signal = 1; signal < NSIG && same; ++signal)
            same = sigismember(&now, signal) == sigismember(&c.originalMask, signal);
        s << ",\"signal_mask_restored\":" << (same ? "true" : "false")
          << ",\"released\":" << (c.detached ? "true" : "false") << '}';
        const auto result = s.str();
        if (result.size() >= capacity) return -ENOSPC;
        memcpy(buffer, result.c_str(), result.size() + 1);
        return 0;
    });
}
extern "C" int nmg_close(void** handle) noexcept {
    if (!handle || !*handle) return -EINVAL;
    return invoke(*handle, [&](Context& c) {
        if (c.observer && !c.detached) {
            if (int error = outcome(c.observer->retire())) return error;
        }
        c.session.reset(); c.listener = FD();
        struct stat current{};
        if (!fstatat(c.directory.fd(), SupervisorEndpoint::socketName, &current, AT_SYMLINK_NOFOLLOW)) {
            if (current.st_dev != c.node.st_dev || current.st_ino != c.node.st_ino) return -ESTALE;
            if (unlinkat(c.directory.fd(), SupervisorEndpoint::socketName, 0)) return -errno;
        } else if (errno != ENOENT) return -errno;
        delete &c; *handle = nullptr;
        return 0;
    });
}
