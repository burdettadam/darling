// SPDX-License-Identifier: GPL-3.0-or-later
// Native service protocol integration only. The fixed sealed Mach-O is an
// independently selected resource; this native target does not execute it.
#include "guest-credential-fixture.h"
#include <darlingserver/exec-transaction.hpp>
#include <darlingserver/exec-supervisor.hpp>
#include <darlingserver/external-supervisor.hpp>
#include <darlingserver/exec-standard-plan.hpp>
#include <darlingserver/filesystem-process-state.hpp>
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
#include <darlingserver/guest-runtime.hpp>
#endif
#include <darlingserver/native-child.hpp>
#include <darlingserver/supervisor-endpoint.hpp>
#include <darlingserver/supervisor-record.hpp>
#include <darlingserver/supervisor-enrollment.hpp>
#include <darlingserver/retained-image-memory.hpp>
#include "supervisor-initial-image.hpp"
#include <cassert>
#include <charconv>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#include <string>
#include <thread>
#include <grp.h>
#include <linux/close_range.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/uio.h>
#include <sys/wait.h>

const security_token_t KERNEL_SECURITY_TOKEN = {{0, 1}};
const audit_token_t KERNEL_AUDIT_TOKEN = {{0}};
extern "C" void dtape_sq_task_tokens_changed(dtape_task_t* task) {
    assert(!pthread_mutex_trylock(&task->xnu_task.lock));
    ++task->notifications;
    assert(!pthread_mutex_unlock(&task->xnu_task.lock));
}

using namespace DarlingServer;
using Observer = NativeExecGenerationObserver;
static const char* testCase = "standards";
static bool standardsActive = false, admitPublished = false;
static unsigned sendAttempts = 0;
static bool failResume = false;
static bool repairCase() { return !strncmp(testCase, "repair", 6); }
static bool pipeIssue() { return !strcmp(testCase, "repair-pipes"); }
static bool changedAfterConfirm() { return !strcmp(testCase, "repair-issued-changed"); }
static bool denied() { return !strcmp(testCase, "repair-issued-denied"); }
static bool lostAck() { return !strcmp(testCase, "repair-issued-lost-ack"); }
static bool lateIssue() { return lostAck() || denied() || changedAfterConfirm() || !strcmp(testCase, "repair-issued"); }
static bool repairEscrow() { return pipeIssue() || lateIssue() || !strcmp(testCase, "repair-escrow") || !strcmp(testCase, "repair-escrow-wrong-null"); }
static int nullControl(int descriptor, unsigned, void*) {
    struct stat actual{}, expected{};
    if (fstat(descriptor, &actual) || stat("/dev/null", &expected)) return -errno;
    const int flags = fcntl(descriptor, F_GETFL);
    if (flags < 0) return -errno;
    return S_ISCHR(actual.st_mode) && actual.st_rdev == expected.st_rdev &&
        actual.st_dev == expected.st_dev && actual.st_ino == expected.st_ino &&
        (flags & O_ACCMODE) == O_RDWR ? 0 : -ESTALE;
}
extern "C" ssize_t __real_sendmsg(int, const msghdr*, int);
extern "C" ssize_t __wrap_sendmsg(int socket, const msghdr* message, int flags) {
    if (lostAck() && message->msg_iovlen == 1 &&
            message->msg_iov[0].iov_len == sizeof(SupervisorIssuedStandards::Frame)) {
        uint32_t format;
        memcpy(&format, message->msg_iov[0].iov_base, sizeof(format));
        if (le32toh(format) == 11) { errno = EPIPE; return -1; }
    }
    bool admit = standardsActive && message->msg_iovlen == 1 &&
        message->msg_iov[0].iov_len == SupervisorStandardProtocol::responseSize;
    if (admit) {
        const auto* body = static_cast<const SupervisorStandardProtocol::Response*>(message->msg_iov[0].iov_base);
        admit = le32toh(body->echo.phase) == dserver_exec_startup_admit;
    }
    if (admit && !strcmp(testCase, "retry") && ++sendAttempts <= 2) {
        errno = sendAttempts == 1 ? EINTR : EAGAIN;
        return -1;
    }
    ssize_t result = __real_sendmsg(socket, message, flags);
    if (admit && result == static_cast<ssize_t>(SupervisorStandardProtocol::responseSize)) admitPublished = true;
    return result;
}
extern "C" long __real_ptrace(enum __ptrace_request, ...);
extern "C" long __wrap_ptrace(int request, ...) {
    va_list args; va_start(args, request);
    pid_t pid = va_arg(args, pid_t); void* address = va_arg(args, void*); void* data = va_arg(args, void*);
    va_end(args);
    if (standardsActive && admitPublished && failResume && request == PTRACE_CONT) {
        failResume = false; errno = ESRCH; return -1;
    }
    return __real_ptrace(static_cast<enum __ptrace_request>(request), pid, address, data);
}
static FD alias(int fd) { FD result(fcntl(fd, F_DUPFD_CLOEXEC, 20)); assert(result.fd() >= 20); return result; }
static void okay(int error, const char* where) {
    if (error) { fprintf(stderr, "%s: %d\n", where, error); abort(); }
}
template<class T> static void sendValue(int fd, const T& value) { assert(write(fd, &value, sizeof(value)) == sizeof(value)); }
template<class T> static T receiveValue(int fd) { T value{}; assert(read(fd, &value, sizeof(value)) == sizeof(value)); return value; }
static void reap(pid_t child) { int status; assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0); }
struct Report { uintptr_t address; size_t page; dev_t device; ino_t inode; int access, seals; };
struct Launch { pid_t server, target; };
using BirthReport = ExternalSupervisor::LaunchAuthority::BirthReport;
static pid_t createReported(BirthReport report, FD& lifetime) {
    int descriptor = -1;
    pid_t pid = NativeChild::create(NativeChild::PidNamespace::Inherit, descriptor);
    assert(pid >= 0);
    if (pid) {
        lifetime = FD(descriptor);
        assert(!NativePidfd::checkDirectIdentity(descriptor, getpid(), pid, getuid(), getgid()));
        assert(NativePidfd::checkDirectIdentity(descriptor, getppid(), pid, getuid(), getgid()) == -ESTALE);
        assert(NativePidfd::checkDirectIdentity(descriptor, getpid(), pid, 1002, getgid()) == -EPERM);
        okay(std::move(report).send(pid, descriptor), "send child handle");
        assert(std::move(report).send(pid, descriptor) == -EBADF);
    }
    return pid;
}
static int targetMain(bool initial) {
    assert(getuid() == 1001 && geteuid() == 1001 && getgid() == 1001);
    int image = -1;
    bool present = false;
    assert(mldr_initial_image_from_env(environ, &image, &present) && present == initial);
    if (initial) {
        assert(image == 10 && unsetenv(MLDR_INITIAL_IMAGE_ENV_NAME) == 0);
    } else {
        // The fixture keeps the same object for identity checks across exec.
        // Only the first launch may receive the loader marker.
        assert(image == -1);
        image = 10;
    }
    okay(mldr_initial_image_validate(image), "target initial source");
    struct stat source{}; assert(fstat(image, &source) == 0);
    size_t page = static_cast<size_t>(sysconf(_SC_PAGESIZE));
    auto* mapping = static_cast<char*>(mmap(nullptr, 2 * page, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
    assert(mapping != MAP_FAILED && mprotect(mapping + page, page, PROT_NONE) == 0);
    memset(mapping, 'P', page);
    Report report{reinterpret_cast<uintptr_t>(mapping), page, source.st_dev, source.st_ino,
        fcntl(image, F_GETFL) & O_ACCMODE, fcntl(image, F_GET_SEALS)};
    sendValue(12, report);
    for (;;) {
        const char command = receiveValue<char>(11);
        if (command == 'X') {
            FD replacement(open("/dev/null", O_RDWR | O_CLOEXEC));
            assert(replacement && dup2(replacement.fd(), 2) == 2);
            sendValue(12, 'X');
            continue;
        }
        if (command == 'P') { sendValue(12, 'P'); continue; }
        if (command == 'A' || command == 'B') {
            if (command == 'A') for (int i : {0, 1, 2}) assert(!close(i));
            for (int i : {13, 14, 15}) assert(fcntl(i, F_GETFD) == -1 && errno == EBADF);
            int enable = 1;
            assert(!setsockopt(11, SOL_SOCKET, SO_PASSCRED, &enable, sizeof(enable)));
            sendValue(12, 'C');
            continue;
        }
        if (command == 'C') { assert(close(STDERR_FILENO) == 0); sendValue(12, 'C'); continue; }
        if (command == 'I' || command == 'W' || command == 'D' || command == 'T') {
            int owned[]{13, 14, 15};
            if (command == 'D' || command == 'T') {
                pollfd wait{11, POLLIN, 0};
                assert(poll(&wait, 1, 2000) == 1);
                std::array<FD, 3> received;
                char tag;
                okay(receiveSupervisorPacket3(11, {getppid(), getuid(), getgid()}, &tag, 1, 3, received),
                    "receive issued descriptions");
                assert(tag == 'D');
                for (size_t i = 0; i < received.size(); ++i) owned[i] = received[i].extract();
            }
            if (command == 'W') {
                assert(close(15) == 0);
                const int wrong = open("/dev/null", O_RDWR | O_CLOEXEC);
                assert(wrong >= 0);
                if (wrong != 15) { assert(dup2(wrong, 15) == 15); close(wrong); }
            }
            auto pipeControl = [](int fd, unsigned i, void*) -> int {
                struct stat a{}, b{};
                if (fstat(fd, &a) || fstat(i, &b)) return -errno;
                if (!S_ISFIFO(a.st_mode) || a.st_dev != b.st_dev || a.st_ino != b.st_ino ||
                    !NativePipe::sameEndpointFlags(fcntl(i, F_GETFL), fcntl(fd, F_GETFL))) return -ESTALE;
                return dserver_native_standard_verify_alias(fd, i) == -ESTALE ? 0 : -ESTALE;
            };
            okay(dserver_native_standard_install_owned(owned, 7, command == 'T' ? +pipeControl : nullControl, nullptr),
                "install fixture-issued descriptions");
            char value;
            if (command == 'T') {
                assert(!dserver_native_standard_verify_alias(1, 2));
                assert(read(0, &value, 1) == 1 && value == 'p');
                assert(write(1, "o", 1) == 1 && write(2, "e", 1) == 1);
            } else assert(read(0, &value, 1) == 0 && write(1, "o", 1) == 1 && write(2, "e", 1) == 1);
            sendValue(12, 'I');
            continue;
        }
        assert(command == 'E' || command == 'R');
        if (command == 'R') sendValue(12, 'R');
        execl("/proc/self/exe", "native-memory-session", "--target", nullptr);
        return 125;
    }
}
namespace DarlingServer {
class NativeNullFixture {
public:
    static int capture(std::shared_ptr<const NativeNull>& output) { return NativeNull::capture(output); }
};

// Only the guest table and startup owner are modeled for the closed-slot case.
class Process {
public:
    using Image = std::shared_ptr<const RetainedImageMemory>;
    std::shared_ptr<ReplacementImageMemoryCapture> capture;
    std::shared_ptr<FD> lifetime;
    Image current;
    std::shared_ptr<const ExecSupervisor> inspector;
    std::shared_ptr<const NativeNull> device;
    std::shared_ptr<const SupervisorStandardObservation> observed;
    std::shared_ptr<const ExecStandardPlan> plan;
    std::array<FD, 3> delivered;

    void attach(FD channel, ucred peer, pid_t target, const FD& pin, const Image& initial) {
        lifetime = std::make_shared<FD>(alias(pin.fd()));
        okay(NativeNullFixture::capture(device), "pin server null device");
        okay(ReplacementImageMemoryCapture::prepare(target, std::move(channel), peer, capture,
            true, true, SupervisorMemoryMode::IndependentReadWrite, true), "prepare replacement");
        okay(capture->bindInitial(initial), "bind initial");
        okay(capture->capture({2, target, 42, 2}, lifetime->fd(), current), "capture replacement");
        std::shared_ptr<const ExecSupervisor> local;
        assert(ExecSupervisor::capture(lifetime, target, 42, 2, local) == -EPERM && !local);
    }

    // The native fixture supplies a task container, image metadata and policy
    // decision. Use the actual credential backend, escrow and transaction.
    void complete(const SupervisorStandardProtocol::Binding& binding) {
        struct Metadata {
            uint32_t uid = 0, gid = 0, mode = 04755;
            const Metadata& metadata() const { return *this; }
            // No installed command is available to this fixture.
            SupervisorStandardProtocol::Command payload() const { return {}; }
        };
        struct Confirmation {
            std::shared_ptr<const ExecStandardPlan> plan;
            std::shared_ptr<FD> lifetime;
            std::shared_ptr<const SupervisorStandardObservation> supervisor;
        };
        struct Selection {
            std::optional<dtape_exec_credential_plan_t> credentialPlan;
            std::shared_ptr<const Metadata> executable = std::make_shared<Metadata>();
            Image image;
            std::shared_ptr<const ExecStandardPlan> standardPlan;
            std::shared_ptr<const Confirmation> standardConfirmation;
            std::shared_ptr<const ExecSupervisor> supervisor;
            std::shared_ptr<BlockingCancellationDomain> blockingDomain = std::make_shared<BlockingCancellationDomain>();
        };
        dtape_task_t task{};
        assert(!pthread_mutex_init(&task.xnu_task.lock, nullptr));
        task.saved_pid = 42;
        dtape_task_initialize_credentials(&task, nullptr);
        fixture_drop_ids(&task, 501, 20);
        const unsigned notifications = task.notifications;
        const auto uid = geteuid();
        const auto gid = getegid();
        auto selected = std::make_shared<Selection>();
        selected->supervisor = inspector;
        selected->image = current;
        selected->standardPlan = plan;
        selected->standardConfirmation = std::make_shared<Confirmation>(Confirmation{plan, lifetime, receipt});
        {
            ExecCredentialBackend backend(&task);
            okay(backend.prepare(*selected->executable, dtape_exec_credential_policy_trusted_set_id,
                selected->credentialPlan.emplace()), "plan fixture credentials");
        }
        ExecTransaction<Filesystem::ProcessState, Selection, ExecStandardPlan> tx;
        auto domain = std::make_shared<BlockingCancellationDomain>();
        auto table = std::make_shared<Filesystem::ProcessState>();
        okay(tx.admit(true, table, selected, {}, domain), "bind fixture task");
        okay(tx.verifySources(), "check issued sources");
        assert(tx.commit(&task, [] { abort(); return 0; }, [] { abort(); }) == -EPERM);
        assert(task.notifications == notifications && task.credentials.effective_uid == 501);
        checkExpiredCapture(binding);
        ReplacementImageMemoryCapture::RepairScope rejected;
        assert(capture->exchangeRepairStop(rejected, false, {}, binding, current, lifetime, plan, observed).error == -ESTALE);
        ReplacementImageMemoryCapture::RepairScope probe;
        auto stale = binding;
        ++stale.attempt;
        ++stale.imageSequence;
        assert(capture->exchangeRepairStop(probe, false, {}, stale, current, lifetime, plan, receipt).error == -ESTALE);
        assert(tx.withRepairStop({}, *capture, stale, current, lifetime,
            [] { abort(); return 0; }).error == -ESTALE);
        bool reached = false, applied = false;
        auto result = tx.withRepairStop({}, *capture, binding, current, lifetime, [&]() -> int {
            reached = true;
            if (int error = tx.admit(true, table, selected, {}, domain)) return error;
            if (int error = tx.commit(&task, [] { return denied() ? -EPERM : 0; }, [&] { applied = true; }))
                return error;
            assert(tx.needsPublication() && task.notifications == notifications);
            return tx.publishCredentials(&task);
        });
        assert(reached == !changedAfterConfirm());
        assert(task.credentials.real_uid == 501 && task.credentials.real_gid == 20);
        if (denied() || changedAfterConfirm()) {
            assert(!result.succeeded() && !applied && task.notifications == notifications);
            if (denied()) assert(result.error == -EPERM);
            assert(task.credentials.effective_uid == 501 && task.credentials.saved_uid == 501);
            capture.reset();
        } else {
            assert(result.succeeded() == !lostAck() && applied && task.notifications == notifications + 1);
            assert(tx.commit(&task, [] { abort(); return 0; }, [] { abort(); }) == -ESTALE);
            assert(tx.publishCredentials(&task) == -ESTALE && task.notifications == notifications + 1);
            assert(!task.credentials.effective_uid && !task.credentials.saved_uid && task.credentials_tainted);
            assert(task.credentials.effective_gid == 20 && task.credentials.saved_gid == 20);
            assert(!task.xnu_task.sec_token.val[0] && !task.xnu_task.audit_token.val[1] &&
                task.xnu_task.audit_token.val[3] == 501);
            if (!lostAck()) {
                assert(capture->exchangeRepairStop(probe, false, {}, binding, current, lifetime, plan, receipt).error == -EALREADY);
                assert(capture->exchangeRepairStop(probe, true, {}, binding, current, lifetime, plan, receipt).error == -EALREADY);
            }
            tx.finishPublication();
        }
        assert(uid == geteuid() && gid == getegid());
        assert(!pthread_mutex_destroy(&task.xnu_task.lock));
    }

    void checkExpiredCapture(const SupervisorStandardProtocol::Binding& binding) {
        // Keep both old receipts alive while the channel's current capture changes.
        ReplacementImageMemoryCapture::RepairScope probe;
        auto saved = capture->_capture.image;
        capture->_capture.image.reset();
        assert(capture->exchangeRepairStop(probe, false, {}, binding, current, lifetime, plan, receipt).error == -ESTALE);
        capture->_capture.image = saved;
    }

    void admit(const SupervisorStandardProtocol::Binding& binding) {
        assert(capture->observeStandards({}, binding, current, lifetime->fd(), observed, true).succeeded());
        assert(observed->slots() == SupervisorStandardProtocol::Slots{});
        auto execPin = std::make_shared<FD>(alias(lifetime->fd()));
        okay(ExecSupervisor::bindEscrow(execPin, binding.nativeProcess, binding.processIdentity,
            binding.attempt, capture, lifetime, inspector), "bind observed replacement");
        assert(!inspector->matchesEscrow(*capture, binding, execPin));
        assert(inspector->beforeIssue(delivered) == -EOPNOTSUPP);
        okay(inspector->beforeEscrowIssue(*capture, binding, lifetime, current, observed, delivered), "closed issue");
        delivered[1] = alias(lifetime->fd());
        assert(inspector->beforeEscrowIssue(*capture, binding, lifetime, current, observed, delivered) == -ESTALE);
        delivered[1] = {};
        auto table = std::make_shared<Filesystem::ExecStandardDescriptors>();
        table->_session = std::make_shared<Filesystem::ProcessState>();
        table->_session->attachment = table->_attachment = 1;
        table->_process = binding.processIdentity;
        table->_image = binding.imageSequence;
        table->_attempt = binding.attempt;
        auto bound = *table;
        bound._image = 0;
        okay(ExecStandardPlan::prepare(ExecStandardPlan::Mode::RepairClosed, table, observed,
            lifetime, device, {}, plan, &bound), "prepare closed slots");
        okay(plan->issueRepair(bound, device, delivered), "issue closed slots");
        assert(capture->escrowStandards({}, binding, current, lifetime, plan, delivered, &bound, device).succeeded());
    }

    std::shared_ptr<const SupervisorStandardObservation> receipt;
    void confirm(const SupervisorStandardProtocol::Binding& binding, SupervisorStandardProtocol::Slots& slots) {
        okay(capture->observeStandards(binding, current, lifetime->fd(), receipt), "confirm closed slots");
        slots = receipt->slots();
        Filesystem::ExecStandardDescriptors::Observation sample{};
        for (size_t i = 0; i < delivered.size(); ++i)
            okay(NativeStandardMetadata::read(delivered[i].fd(), 0, sample.slots[i]), "issued metadata");
        assert(Filesystem::ExecStandardDescriptors::matchesSupervisor(sample, slots));
        okay(plan->verifyAliases(delivered), "verify retained aliases");
    }
};
class RetainedImageMemoryFixture {
public:
    using Image = std::shared_ptr<const RetainedImageMemory>;
    static Image capture(int channel, ucred service, pid_t target, const FD& lifetime, uint64_t sequence) {
        Image image; bool sent = false;
        SupervisorCaptureBinding selected{sequence ? 2u : 1u, target, 42, sequence};
        auto result = RetainedImageMemory::exchangeCaptureOnChannel({}, channel, service, selected,
            lifetime.fd(), image, sent, SupervisorMemoryMode::IndependentReadWrite);
        assert(sent && result.succeeded() && image && image->_read);
        return image;
    }
    static int read(const Image& image, uintptr_t address, void* buffer, size_t size) {
        return image->_read->read(address, buffer, size);
    }
    static int write(const Image& image, uintptr_t address, const void* buffer, size_t size) {
        auto result = image->deliver(address, static_cast<const uint8_t*>(buffer), size);
        return result.error ? result.error : result.transferred == size ? 0 : -EFAULT;
    }
};
}
static void memoryChecks(const RetainedImageMemoryFixture::Image& image, pid_t target, const Report& report) {
    char value;
    iovec local{&value, 1}, remote{reinterpret_cast<void*>(report.address), 1};
    errno = 0; assert(process_vm_readv(target, &local, 1, &remote, 1, 0) == -1 && errno == EPERM);
    okay(RetainedImageMemoryFixture::read(image, report.address, &value, 1), "receipt read"); assert(value == 'P');
    okay(RetainedImageMemoryFixture::write(image, report.address, "X", 1), "receipt write");
    okay(RetainedImageMemoryFixture::read(image, report.address, &value, 1), "receipt reread"); assert(value == 'X');
    assert(RetainedImageMemoryFixture::read(image, report.address + report.page, &value, 1) == -EFAULT);
    assert(RetainedImageMemoryFixture::write(image, report.address + report.page, "X", 1) == -EFAULT);
}
static void serverMain(pid_t service, int source, int nativeGate,
        int targetCommand, int targetCommandsWrite, int targetReportRead, int targetReportWrite, int rootReports,
        const std::array<int, 3>& issued, BirthReport targetLink) {
    FD targetPin;
    pid_t target = createReported(std::move(targetLink), targetPin);
    if (!target) {
        // Escrow launches have only the production readiness gate.
        assert(receiveValue<char>(targetCommand) == '.');
        if (!repairEscrow()) assert(receiveValue<char>(nativeGate) == 'G');
        auto image = alias(source), command = alias(targetCommand), report = alias(targetReportWrite);
        if (pipeIssue()) for (int i : {0, 1, 2}) assert(dup2(issued[i], i) == i);
        std::array<FD, 3> privateCopies;
        if (repairCase() && !lateIssue() && !pipeIssue()) for (size_t i = 0; i < issued.size(); ++i) privateCopies[i] = alias(issued[i]);
        assert(dup2(image.fd(), 10) == 10 && dup2(command.fd(), 11) == 11 && dup2(report.fd(), 12) == 12);
        if (repairCase() && !lateIssue() && !pipeIssue()) for (size_t i = 0; i < issued.size(); ++i)
            assert(dup2(privateCopies[i].fd(), 13 + static_cast<int>(i)) == 13 + static_cast<int>(i));
        assert(syscall(SYS_close_range, 3U, ~0U, CLOSE_RANGE_CLOEXEC) == 0);
        assert(clearenv() == 0);
        okay(SupervisorInitialImage::exportForLoader(10), "export first image");
        for (int fd : {11, 12}) assert(fcntl(fd, F_SETFD, 0) == 0);
        if (repairCase() && !lateIssue() && !pipeIssue()) for (int fd : {13, 14, 15}) assert(fcntl(fd, F_SETFD, 0) == 0);
        execl("/proc/self/exe", "native-memory-session", "--initial-target", nullptr);
        _exit(125);
    }
    assert(close(nativeGate) == 0 && close(targetReportWrite) == 0);
    sendValue(rootReports, Launch{getpid(), target});
    SupervisorEndpoint::NativeConnection connection;
    okay(SupervisorEndpoint::connectNative(target, connection), "connect listener");
    assert(connection.peer.pid == service && !connection.peer.uid && !connection.peer.gid);
    SupervisorEnrollment enrollment; enrollment.nativeProcess = target; enrollment.manifest.fill(7);
    FD initial, replacement;
    const bool escrow = repairEscrow();
    okay(SupervisorTransport::enroll(connection.control.fd(), connection.peer, enrollment,
        targetPin.fd(), initial, replacement, escrow), "enroll");
    if (escrow) {
        okay(ExecNativeObservers::inspect(targetPin.fd()), "unobserved before gate");
        okay(SupervisorTransport::awaitObserver(connection.control.fd(), connection.peer, targetPin.fd()),
            "observer before startup release");
        assert(ExecNativeObservers::inspect(targetPin.fd()) == -EPERM);
    }
    sendValue(targetCommandsWrite, '.');
    okay(sendSupervisorPacket(connection.control.fd(), &supervisorChildReleased,
        sizeof(supervisorChildReleased)), "confirm startup release");
    connection = {};
    sendValue(rootReports, 'N');
    Report first = receiveValue<Report>(targetReportRead); sendValue(rootReports, first);
    auto old = RetainedImageMemoryFixture::capture(initial.fd(), {service, 0, 0}, target, targetPin, 0);
    memoryChecks(old, target, first);
    pollfd eof{initial.fd(), POLLIN, 0}; assert(poll(&eof, 1, 2000) == 1);
    char byte; assert(recv(initial.fd(), &byte, 1, MSG_DONTWAIT) == 0);
    initial = FD(); sendValue(rootReports, '1');
    Report second = receiveValue<Report>(targetReportRead); sendValue(rootReports, second);
    assert(RetainedImageMemoryFixture::read(old, first.address, &byte, 1) == -ESRCH);
    Process closed;
    if (lateIssue()) closed.attach(std::move(replacement), {service, 0, 0}, target, targetPin, old);
    auto current = lateIssue() ? closed.current :
        RetainedImageMemoryFixture::capture(replacement.fd(), {service, 0, 0}, target, targetPin, 2);
    memoryChecks(current, target, second);
    old.reset(); current.reset();
    sendValue(rootReports, '2');
    if (repairCase()) {
        sendValue(targetCommandsWrite, pipeIssue() ? 'B' : lateIssue() ? 'A' : 'C');
        assert(receiveValue<char>(targetReportRead) == 'C');
    }
    using Protocol = SupervisorStandardProtocol;
    Protocol::Binding standard{3, target, 42, 2, 2, dserver_exec_startup_admit, 0};
    std::array<FD, 3> pipeRights;
    auto exchange = [&](Protocol::Binding selected, Protocol::Slots& slots) {
        Protocol::Request request{}; Protocol::Response response{};
        SupervisorTransport::Reply reply; bool sent = false;
        const bool incoming = pipeIssue() && selected.phase == dserver_exec_startup_admit;
        okay(Protocol::encode(selected, request, incoming), "standard encode");
        auto outcome = SupervisorTransport::exchange({}, replacement.fd(), {service, 0, 0},
            &request, sizeof(request), &response, sizeof(response), incoming ? 3 : 0, targetPin.fd(), reply, sent,
            incoming ? SupervisorTransport::ReplyKind::StartupStandards : SupervisorTransport::ReplyKind::ExistingProtocol);
        if (incoming) pipeRights = std::move(reply.streams);
        if (outcome.stop == NativeWorkStop::Cancelled) return -ECANCELED;
        if (outcome.stop == NativeWorkStop::TimedOut) return -ETIMEDOUT;
        if (!outcome.succeeded()) return outcome.error;
        assert(sent); return Protocol::decode(request, response, slots);
    };
    Protocol::Slots admit{}, confirm{};
    if (lateIssue()) {
        for (int fd : issued) assert(fd == -1);
        closed.admit(standard);
        admit = closed.observed->slots();
    } else okay(exchange(standard, admit), "standard Admit");
    if (pipeIssue()) {
        for (const auto& slot : admit) assert(slot.present && S_ISFIFO(slot.mode));
    } else if (repairCase()) assert(!admit[2].present);
    if (repairEscrow() && !lateIssue()) {
        SupervisorIssuedStandards::Frame request{}, ack{};
        okay(SupervisorIssuedStandards::encodeRepair(standard, request), "encode repair");
        auto rights = issued;
        if (pipeIssue()) for (size_t i = 0; i < rights.size(); ++i) rights[i] = pipeRights[i].fd();
        FD wrong;
        if (!strcmp(testCase, "repair-escrow-wrong-null")) {
            wrong = FD(open("/dev/null", O_RDWR | O_CLOEXEC));
            assert(wrong.fd() >= 3);
            rights[2] = wrong.fd();
        }
        SupervisorTransport::Reply reply;
        bool started = false;
        const auto outcome = SupervisorTransport::exchange({}, replacement.fd(), {service, 0, 0},
            &request, sizeof(request), &ack, sizeof(ack), 0, targetPin.fd(), reply, started,
            SupervisorTransport::ReplyKind::IssuedStandards, rights.data(), rights.size());
        assert(started);
        if (wrong) {
            assert(!outcome.succeeded() && (outcome.error == -EPIPE || outcome.error == -ECONNRESET ||
                (outcome.error == -EPROTO && SupervisorTransport::channelShutdownStatus(replacement.fd()) != 0)));
            replacement = FD();
            sendValue(rootReports, 'F');
            int status;
            assert(waitpid(target, &status, 0) == target && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL);
            _exit(0);
        }
        assert(outcome.succeeded());
        okay(SupervisorIssuedStandards::validateRepair(ack, standard), "verify repair acknowledgment");
    }
    const bool repairFailure = repairCase() && strcmp(testCase, "repair") && !repairEscrow();
    const bool failure = repairFailure || !strcmp(testCase, "queued-exec") || !strcmp(testCase, "cancel") || !strcmp(testCase, "resume-fail");
    if (!strcmp(testCase, "queued-exec")) {
        sendValue(targetCommandsWrite, 'R');
        assert(receiveValue<char>(targetReportRead) == 'R');
        char path[64], bytes[8192];
        assert(snprintf(path, sizeof(path), "/proc/%d/status", target) > 0);
        const auto limit = NativeWorkContext::Clock::now() + std::chrono::seconds(5);
        for (;;) {
            std::string_view record;
            okay(NativeProc::readRecord(path, bytes, sizeof(bytes), record), "queued exec status");
            if (record.find("\nState:\tt") != std::string_view::npos) break;
            assert(NativeWorkContext::Clock::now() < limit); (void)poll(nullptr, 0, 1);
        }
    } else if (lateIssue() || pipeIssue()) {
        auto& sources = pipeIssue() ? pipeRights : closed.delivered;
        const int rights[] = {sources[0].fd(), sources[1].fd(), sources[2].fd()};
        sendValue(targetCommandsWrite, pipeIssue() ? 'T' : 'D');
        okay(sendSupervisorPacket3(targetCommandsWrite, "D", 1, rights, 3), "deliver issued descriptions");
        assert(receiveValue<char>(targetReportRead) == 'I');
    } else if (repairCase() && strcmp(testCase, "repair-cancel")) {
        sendValue(targetCommandsWrite, !strcmp(testCase, "repair-wrong-null") ? 'W' : 'I');
        assert(receiveValue<char>(targetReportRead) == 'I');
    } else if (!failure) {
        sendValue(targetCommandsWrite, 'P');
        assert(receiveValue<char>(targetReportRead) == 'P');
    }
    standard.phase = dserver_exec_startup_confirm;
    if (lateIssue()) closed.confirm(standard, confirm);
    const int confirmation = lateIssue() ? 0 : exchange(standard, confirm);
    if (failure) {
        bool closedPacketStream = false;
        if (confirmation == -EPROTO) {
            // The packet decoder rejects EOF as an incomplete message. Only
            // a confirmed kernel hangup and empty peek classify it as closure.
            pollfd closed{replacement.fd(), POLLIN | POLLRDHUP, 0};
            closedPacketStream = poll(&closed, 1, 0) == 1 && (closed.revents & (POLLRDHUP | POLLHUP)) &&
                recv(replacement.fd(), &byte, 1, MSG_PEEK | MSG_DONTWAIT) == 0;
        }
        const bool terminal = confirmation == -EPIPE || confirmation == -ECONNRESET ||
            confirmation == -ESRCH || closedPacketStream;
        if (!terminal) okay(confirmation ? confirmation : -EIO, "terminal Confirm classification");
        assert(terminal);
    }
    else {
        okay(confirmation, "standard Confirm");
        if (pipeIssue()) {
            for (const auto& slot : confirm) assert(slot.present && S_ISFIFO(slot.mode) && !slot.descriptorFlags);
        } else if (repairCase()) {
            for (const auto& slot : confirm) assert(slot.present && S_ISCHR(slot.mode) && !slot.descriptorFlags);
        } else assert(admit == confirm);
    }
    if (!failure && (lateIssue() || pipeIssue())) {
        const char command = changedAfterConfirm() ? 'X' : 'P';
        sendValue(targetCommandsWrite, command);
        assert(receiveValue<char>(targetReportRead) == command);
        standard.phase = dserver_exec_startup_admit;
        if (lateIssue()) {
            closed.complete(standard);
        } else {
            SupervisorIssuedStandards::Frame request{}, expected{}, response{};
            okay(SupervisorIssuedStandards::completion(standard, request, expected), "encode completion");
            SupervisorTransport::Reply reply;
            bool sent = false;
            auto outcome = SupervisorTransport::exchange({}, replacement.fd(), {service, 0, 0},
                &request, sizeof(request), &response, sizeof(response), 0, targetPin.fd(), reply, sent);
            assert(outcome.succeeded() && sent && !memcmp(&response, &expected, sizeof(response)));
            okay(SupervisorIssuedStandards::publication(standard, request, expected), "encode publication");
            sent = false;
            outcome = SupervisorTransport::exchange({}, replacement.fd(), {service, 0, 0},
                &request, sizeof(request), &response, sizeof(response), 0, targetPin.fd(), reply, sent);
            assert(outcome.succeeded() && sent && !memcmp(&response, &expected, sizeof(response)));
        }
    }
    if (!pipeIssue()) replacement = FD();
    sendValue(rootReports, failure ? 'F' : 'S');
    int status;
    assert(waitpid(target, &status, 0) == target && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL);
    _exit(0);
}
// Only the native VM fixture transports its test pipes in argv. The two
// executable boundaries use the production report and initial-image helpers.
using TestPipes = std::array<int, 9>;
[[noreturn]] static void execStage(int executable, pid_t service, int source, const TestPipes& pipes,
        BirthReport* server, BirthReport& child) {
    assert(!syscall(SYS_close_range, 3U, ~0U, CLOSE_RANGE_CLOEXEC));
    assert(!clearenv());
    okay(SupervisorInitialImage::exportForLoader(source), "pass initial image");
    FD first, second;
    if (server) {
        assert(server->passToExec(getpid(), first) == -EPERM && !first);
        okay(server->passToExec(service, first), "pass server report");
    }
    okay(child.passToExec(service, second), "pass child report");
    std::vector<std::string> args{"memory-session", server ? "--caller-stage" : "--server-stage",
        testCase, std::to_string(service), std::to_string(first.fd()), std::to_string(second.fd())};
    for (int fd : pipes) {
        if (fd >= 0) assert(fd >= 3 && !fcntl(fd, F_SETFD, 0));
        args.push_back(std::to_string(fd));
    }
    std::vector<char*> values;
    for (auto& arg : args) values.push_back(arg.data());
    values.push_back(nullptr);
    execveat(executable, "", values.data(), environ, AT_EMPTY_PATH);
    _exit(126);
}
static int nativeStage(char** argv, bool caller) {
    assert(getuid() == 1001 && geteuid() == 1001 && getgid() == 1001 && getegid() == 1001);
    testCase = argv[2];
    auto number = [](const char* text) {
        int value;
        auto end = text + strlen(text);
        auto result = std::from_chars(text, end, value);
        assert(result.ec == std::errc{} && result.ptr == end);
        return value;
    };
    pid_t service = number(argv[3]);
    int first = number(argv[4]), second = number(argv[5]);
    assert(service > 1 && (caller ? service == getppid() && first >= 3 : first == -1));
    assert(second >= 3 && second != first);
    ExternalSupervisor::LaunchAuthority::CallerDelivery delivery;
    if (caller) {
        FD duplicate(fcntl(first, F_DUPFD, 3)), other(fcntl(first, F_DUPFD, 3));
        assert(duplicate && other);
        assert(delivery.recoverReports(std::move(duplicate), std::move(other)) == -EINVAL && !delivery);
        okay(delivery.recoverReports(FD(first), FD(second)), "recover report pair");
        assert(fcntl(first, F_GETFD) == FD_CLOEXEC);
    } else {
        okay(delivery.child.inherit(FD(second)), "inherit child report");
        assert(!checkReportPeer(delivery.child.channel.fd(), service));
    }
    assert(fcntl(second, F_GETFD) == FD_CLOEXEC);
    int source = -1;
    bool present = false;
    assert(mldr_initial_image_from_env(environ, &source, &present) && present);
    assert(!unsetenv(MLDR_INITIAL_IMAGE_ENV_NAME) && !mldr_initial_image_validate(source));
    assert(!fcntl(source, F_SETFD, FD_CLOEXEC));
    TestPipes pipes;
    for (size_t i = 0; i < pipes.size(); ++i) {
        pipes[i] = number(argv[6 + i]);
        if (pipes[i] >= 0) assert(!fcntl(pipes[i], F_SETFD, FD_CLOEXEC));
    }
    if (!caller) {
        serverMain(service, source, pipes[0], pipes[1], pipes[2], pipes[3], pipes[4], pipes[5],
            {pipes[6], pipes[7], pipes[8]}, std::move(delivery.child));
        return 1;
    }
    FD serverPin;
    pid_t server = createReported(std::move(delivery.server), serverPin);
    if (!server) {
        FD executable(open("/proc/self/exe", O_PATH | O_CLOEXEC));
        assert(executable);
        execStage(executable.fd(), service, source, pipes, nullptr, delivery.child);
    }
    serverPin = {};
    delivery.child = {};
    assert(!syscall(SYS_close_range, 3U, ~0U, 0));
    reap(server);
    return 0;
}
// Installed binaries. Ordinary ComposeFS startup must refuse before init.
static int installedOwner() {
    alarm(20);
    assert(!getuid() && !prctl(PR_SET_CHILD_SUBREAPER, 1));
    int server[2], init[2], enable = 1;
    for (int* link : {server, init}) {
        assert(!socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, link));
        assert(!setsockopt(link[0], SOL_SOCKET, SO_PASSCRED, &enable, sizeof(enable)));
    }
    int handle;
    const pid_t service = getpid();
    const pid_t caller = NativeChild::create(NativeChild::PidNamespace::Inherit, handle);
    assert(caller >= 0);
    if (!caller) {
        assert(!setgroups(0, nullptr) && !setresgid(1001,1001,1001) && !setresuid(1001,1001,1001));
        assert(!prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0));
        assert(!chdir("/var/lib/owner-test") && !clearenv());
        assert(!setenv("STATE_DIRECTORY", "/var/lib/owner-test", 1));
        assert(!syscall(SYS_close_range, 3U, ~0U, CLOSE_RANGE_CLOEXEC));
        FD first, second;
        assert(!BirthReport{FD(server[1])}.passToExec(service, first));
        assert(!BirthReport{FD(init[1])}.passToExec(service, second));
        auto a = std::to_string(first.fd()), b = std::to_string(second.fd());
        execl("/usr/bin/darling", "darling", "--supervised-start", a.c_str(), b.c_str(), nullptr);
        _exit(126);
    }
    FD lifetime(handle);
    close(server[1]);
    close(init[1]);
    std::array<FD,1> pins;
    pid_t daemon = -1;
    pollfd pending{server[0], POLLIN, 0};
    assert(poll(&pending, 1, 10000) == 1);
    okay(receiveSupervisorPacketN(server[0], {caller,1001,1001}, &daemon,
        sizeof(daemon), 1, pins), "ordinary owner birth");
    assert(daemon > 1 && daemon != caller && daemon != service);
    int status;
    assert(waitpid(caller, &status, 0) == caller && WIFEXITED(status) && WEXITSTATUS(status) == EX_OSERR);
    assert(processLifetimeStatus(pins[0].fd()) == -ESRCH);
    char byte;
    assert(recv(init[0], &byte, 1, MSG_DONTWAIT) == 0);
    assert(waitpid(-1, &status, WNOHANG) == -1 && errno == ECHILD);
    return 0;
}

int main(int argc, char** argv) {
    if (argc == 2 && !strcmp(argv[1], "--installed-owner")) return installedOwner();
    if (argc == 15 && !strcmp(argv[1], "--caller-stage")) return nativeStage(argv, true);
    if (argc == 15 && !strcmp(argv[1], "--server-stage")) return nativeStage(argv, false);
    if (argc == 2 && !strcmp(argv[1], "--ordinary-caller")) {
        assert(getuid() == 1001 && geteuid() == 1001 && getgid() == 1001 && getegid() == 1001);
        assert(getgroups(0, nullptr) == 0 && prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) == 1);
        int image = -1;
        bool present = false;
        assert(mldr_initial_image_from_env(environ, &image, &present) && present);
        assert(!mldr_initial_image_validate(image));
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--initial-target")) return targetMain(true);
    if (argc == 2 && !strcmp(argv[1], "--target")) return targetMain(false);
    if (geteuid() || NativeImageMemory::nonforcingPolicy()) return 77;
    assert(argc == 3 || argc == 4); alarm(45);
    if (argc == 4) testCase = argv[3];
    assert(!strcmp(testCase, "owner-retry") || !strcmp(testCase, "standards") || !strcmp(testCase, "retry") || !strcmp(testCase, "queued-exec") ||
        !strcmp(testCase, "cancel") || !strcmp(testCase, "resume-fail") || !strcmp(testCase, "repair") ||
        !strcmp(testCase, "repair-wrong-null") || !strcmp(testCase, "repair-missing") ||
        !strcmp(testCase, "repair-wrong-binding") || !strcmp(testCase, "repair-cancel") || repairEscrow());
    SupervisorInitialImage::Digest digest{};
    assert(strlen(argv[2]) == digest.size() * 2);
    for (size_t i = 0; i < digest.size(); ++i) {
        unsigned value; auto parsed = std::from_chars(argv[2] + i * 2, argv[2] + i * 2 + 2, value, 16);
        assert(parsed.ec == std::errc{} && parsed.ptr == argv[2] + i * 2 + 2); digest[i] = static_cast<uint8_t>(value);
    }
    FD source(open(argv[1], O_RDONLY | O_NOFOLLOW | O_CLOEXEC));
    std::optional<SupervisorInitialImage> snapshot;
    okay(SupervisorInitialImage::prepare(source.fd(), digest, snapshot), "prepare selected initial image");
    FD image(open("/proc/self/exe", O_PATH | O_CLOEXEC)); assert(image.fd() >= 0);
    // This isolated VM owns a fresh runtime directory. Never reuse a
    // running service's directory or remove a pre-existing socket.
    constexpr auto directory = "/run/darling";
    if (mkdir(directory, 0755) || chmod(directory, 0755)) return 1;
    FD dir, listener;
    okay(SupervisorEndpoint::runtimeDirectory(dir), "pin runtime directory");
    okay(SupervisorEndpoint::listenNative(1001, listener), "listen");
    struct stat bound{};
    assert(fstatat(dir.fd(), SupervisorEndpoint::socketName, &bound, AT_SYMLINK_NOFOLLOW) == 0);
    assert(S_ISSOCK(bound.st_mode) && !bound.st_uid && bound.st_gid == 1001 && (bound.st_mode & 07777) == 0660);
    std::array<std::shared_ptr<NativePipe>, 3> grants{};
    FD inputPeer, outputPeer, input, output;
    NativeStandardSnapshot controls;
    std::array<int, 3> issuedNumbers{{-1, -1, -1}};
    if (repairCase() && !lateIssue() && !pipeIssue()) for (size_t i = 0; i < issuedNumbers.size(); ++i) {
        FD descriptor(open("/dev/null", O_RDWR | O_CLOEXEC));
        assert(descriptor.fd() >= 3);
        okay(controls.record(i, std::move(descriptor)), "retain independently issued control");
        issuedNumbers[i] = controls.slots[i].fd();
    }
    if (pipeIssue()) {
        grants[0] = NativePipe::create(input, inputPeer);
        grants[1] = grants[2] = NativePipe::create(outputPeer, output);
        issuedNumbers = {input.fd(), output.fd(), output.fd()};
        sendValue(inputPeer.fd(), 'p');
    }
    int start[2], commands[2], reports[2], targetReports[2];
    for (int* fds : {start, commands, reports, targetReports}) {
        if (fds == commands && (lateIssue() || pipeIssue())) assert(!socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, fds));
        else assert(pipe2(fds, O_CLOEXEC) == 0);
    }
    const pid_t service = getpid();
    std::array<uint8_t, 32> manifest; manifest.fill(7);
    const int watched = listener.fd();
    auto selection = [&](uid_t uid, gid_t gid) {
        auto result = std::make_unique<SupervisorSelection>();
        result->selection.generation.manifestDigest = manifest;
        result->selection.launcherUid = uid;
        result->selection.launcherGid = gid;
        result->caller = alias(image.fd());
        result->server = alias(image.fd());
        result->loader = alias(image.fd());
        result->initialImage = alias(snapshot->descriptor());
        return result;
    };
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
    // The fixture supplies installation pins and admits a synthetic request.
    // Exercise the service's own caller, watch and observer for escrow.
    struct Runtime final : SupervisorService::RuntimeIntake {
        using Caller = DirectCaller;
        auto& install(FD socket, std::unique_ptr<const SupervisorSelection> pins) {
            return owner.emplace(std::move(socket), std::move(pins));
        }
        void listen(const std::vector<gid_t>& groups) {
            expectedGroups = groups;
            sd_event* event = nullptr;
            assert(sd_event_new(&event) >= 0);
            loop.reset(event);
            intake.emplace(*owner);
            okay(intake->listen(event, 1001), "attach runtime");
            running = true;
        }
    } runtime;
    auto& pending = runtime.install(std::move(listener), selection(1001, 1001));
    std::optional<Runtime::Caller> direct;
#else
    ExternalSupervisor::LaunchAuthority pending(std::move(listener), selection(1001, 1001));
#endif
    // Independent fixture connector. The listener is private to this attempt
    // and never carries an enrollment packet or a launch instruction.
    FD requestChannel;
    pid_t requester = -1;
    auto finishRequest = [&] {
        requestChannel = {};
        reap(requester);
        requester = -1;
    };
    // Exercise empty and nonempty installed group lists across the same
    // connector, launch and post-exec identity checks.
    const std::vector<gid_t> groups = repairCase() ? std::vector<gid_t>{1002, 1003} : std::vector<gid_t>{};
    enum class Intake { Normal, ForeignSender, Discard };
    auto begin = [&](ExternalSupervisor::LaunchAuthority& owner, Intake mode = Intake::Normal) {
        const int originalListener = owner.listener();
        assert(originalListener >= 3 && requester == -1 && !requestChannel);
        FD endpoint(socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0));
        sockaddr_un name{};
        name.sun_family = AF_UNIX;
        auto* address = reinterpret_cast<sockaddr*>(&name);
        const int enabled = 1;
        assert(!setsockopt(endpoint.fd(), SOL_SOCKET, SO_PASSCRED, &enabled, sizeof(enabled)));
        assert(!bind(endpoint.fd(), address, sizeof(sa_family_t)));
        socklen_t length = sizeof(name);
        assert(!getsockname(endpoint.fd(), address, &length) && !listen(endpoint.fd(), 1));
        requester = fork();
        assert(requester >= 0);
        if (!requester) {
            alarm(45);
            assert(!syscall(SYS_close_range, 3U, ~0U, 0));
            assert(!setgroups(groups.size(), groups.data()) && !setresgid(1001, 1001, 1001) && !setresuid(1001, 1001, 1001));
            FD client(socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0));
            assert(!connect(client.fd(), address, length));
            assert(receiveValue<char>(client.fd()) == '?');
            if (mode == Intake::ForeignSender) {
                // A child process with the same ordinary IDs can inherit
                // the socket. It is not the pinned connector.
                const pid_t sender = fork();
                assert(sender >= 0);
                if (!sender) {
                    sendValue(client.fd(), SupervisorTransport::RequestLifetime::startMarker);
                    _exit(0);
                }
                reap(sender);
            } else {
                sendValue(client.fd(), SupervisorTransport::RequestLifetime::startMarker);
            }
            char command;
            auto count = read(client.fd(), &command, 1);
            if (count == 1) {
                if (command == 'S')
                    sendValue(client.fd(), SupervisorTransport::RequestLifetime::startMarker);
                else
                    assert(command == 'D' && !shutdown(client.fd(), SHUT_WR));
                count = read(client.fd(), &command, 1);
            }
            _exit(count == 0 ? 0 : 1);
        }
        requestChannel = FD(accept4(endpoint.fd(), nullptr, nullptr, SOCK_CLOEXEC));
        using Lifetime = SupervisorTransport::RequestLifetime;
        const ucred peer{requester, 1001, 1001};
        Lifetime request, connection;
        okay(connection.retain(requestChannel.fd(), peer, Lifetime::Check::LifetimeOnly), "retain connection");
        okay(request.retain(requestChannel.fd(), peer, Lifetime::Check::OrdinaryIds), "retain ordinary requester");
        assert(owner.begin({}) == -ENODATA);
        assert(owner.begin(std::move(connection)) == -EPERM);
        for (auto ids : {std::pair{1002, 1001}, std::pair{1001, 1002}}) {
            ExternalSupervisor::LaunchAuthority other(alias(watched), selection(ids.first, ids.second));
            assert(other.begin(request) == -EPERM && !other.hasInputs());
        }
        assert(!owner.hasInputs() && owner.listener() == originalListener);
        assert(owner.begin(request) == -EAGAIN && !owner.hasInputs());
        sendValue(requestChannel.fd(), '?');
        pollfd ready{requestChannel.fd(), POLLIN, 0};
        assert(poll(&ready, 1, 2000) == 1 && ready.revents == POLLIN);
        if (mode == Intake::ForeignSender) {
            assert(owner.begin(request) == -EPROTO && !owner.hasInputs());
            assert(owner.begin(request) == -EALREADY && !owner.hasInputs());
            return;
        }
        auto duplicate = request;
        ExternalSupervisor::LaunchAuthority::StartIntent intent(owner);
        assert(intent.begin() == -ENODATA);
        assert(!intent.receive(request) && !owner.hasInputs());
        assert(intent.request().retainedAt() == request.retainedAt());
        assert(intent.receive(duplicate) == -EBUSY);
        if (mode == Intake::Discard) {
            intent.discard();
            assert(intent.begin() == -ENODATA && !owner.hasInputs());
            assert(intent.receive(duplicate) == -EALREADY && !owner.hasInputs());
            return;
        }
        assert(!intent.begin());
        assert(intent.begin() == -ENODATA);
        ExternalSupervisor::LaunchAuthority replay(alias(watched), selection(1001, 1001));
        assert(replay.begin(duplicate) == -EALREADY && !replay.hasInputs());
    };
    if (!strcmp(testCase, "cancel")) {
        begin(pending, Intake::ForeignSender);
        finishRequest();
        begin(pending, Intake::Discard);
        finishRequest();
    }
    auto identity = [&] {
        NativeExecGenerationObserver::CaptureIdentity profile{
            1001, 1001, groups, FD(open("/proc/self/ns/user", O_RDONLY | O_CLOEXEC))};
        if (!strcmp(testCase, "cancel")) {
            profile.procRoot = FD(open("/proc", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
            assert(profile.procRoot.fd() >= 0);
        }
        return profile;
    };
    ExternalSupervisor::LaunchAuthority::CallerDelivery delivery;
    if (!strcmp(testCase, "owner-retry")) {
        // Use actual installed pins and the same request/launch authority
        // across a refused host identity and a fresh ordinary dispatch.
        FD state(open("/var/lib/owner-test", O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
        assert(state);
        auto installed = selection(1001, 1001);
        struct stat info{};
        okay(SupervisorRecord::pinCaller(installed->caller, info), "pin installed CLI");
        okay(SupervisorRecord::pinServer(installed->server, info), "pin installed server");
        ExternalSupervisor::LaunchAuthority owner(alias(watched), std::move(installed));
        // Once released the caller is owned by its reaper. Cancel a live
        // request before either birth report, then reuse the same listener.
        begin(owner);
        ExternalSupervisor::LaunchAuthority::CallerWatch* releaseWatch = nullptr;
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
        sigset_t blocked, saved;
        sigemptyset(&blocked);
        sigaddset(&blocked, SIGCHLD);
        assert(!sigprocmask(SIG_BLOCK, &blocked, &saved));
        sd_event* loop = nullptr;
        assert(sd_event_new(&loop) >= 0);
        SupervisorEvent::RuntimeCaller releasedWatch(loop);
        releaseWatch = &releasedWatch;
#endif
        auto release = [&](ExternalSupervisor::LaunchAuthority::CallerWatch* watch, bool earlyExit) {
            const pid_t pid = owner.createCaller(identity(), mldr_initial_image_validate, delivery, false, {}, watch);
            assert(pid >= 0);
            if (!pid) {
                assert(!prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0));
                assert(!setgroups(0, nullptr) && !setresgid(1001,1001,1001) && !setresuid(1001,1001,1001));
                sendValue(reports[1], 'A');
                if (earlyExit) _exit(0);
                pause();
                _exit(1);
            }
            assert(receiveValue<char>(reports[0]) == 'A');
            return pid;
        };
        const pid_t released = release(releaseWatch, false);
        FD retained;
        okay(owner.copyCallerLifetime(retained), "pin released caller");
        auto disconnectRequest = [&] {
            sendValue(requestChannel.fd(), 'D');
            pollfd disconnect{requestChannel.fd(), POLLRDHUP, 0};
            assert(poll(&disconnect, 1, 2000) == 1 && (disconnect.revents & POLLRDHUP));
        };
        disconnectRequest();
        pid_t launcher = -1, target = -1;
        assert(owner.bindReported(launcher, target) == -ECANCELED);
        assert(launcher == -1 && target == -1 && !processLifetimeStatus(retained.fd()));
        assert(owner.retireIfStopped() == -ECANCELED && !owner.hasInputs());
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
        siginfo_t cancelled{};
        assert(releasedWatch.wait(cancelled) == -ECANCELED && !cancelled.si_pid);
        assert(releasedWatch.wait(cancelled) == -ENODATA);
        assert(waitpid(released, nullptr, WNOHANG) == -1 && errno == ECHILD);
#else
        NativeChild::killAndReap(released, retained.fd());
#endif
        assert(processLifetimeStatus(retained.fd()) == -ESRCH);
        finishRequest();
        assert(waitpid(-1, nullptr, WNOHANG) == -1 && errno == ECHILD);
        for (bool ordinary : {false, true}) {
            begin(owner);
            ExternalSupervisor::LaunchAuthority::CallerWatch* watch = nullptr;
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
            SupervisorEvent::RuntimeCaller attempt(loop);
            watch = &attempt;
#endif
            const pid_t caller = owner.createCaller(identity(), mldr_initial_image_validate, delivery, false, {}, watch);
            assert(caller >= 0);
            if (!caller) {
                assert(!prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0));
                if (ordinary) {
                    assert(!setgroups(0, nullptr) && !setresgid(1001,1001,1001) && !setresuid(1001,1001,1001));
                }
                int error = std::move(delivery).execOrdinaryOwner(state.fd());
                assert(!ordinary && error == -EPERM && !delivery);
                assert(std::move(delivery).execOrdinaryOwner(state.fd()) == -ENODATA);
                _exit(0);
            }
            assert(!delivery);
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
            siginfo_t status{};
            assert(!attempt.wait(status) && status.si_pid == caller && status.si_code == CLD_EXITED);
            assert(status.si_status == (ordinary ? EX_OSERR : 0));
            assert(waitpid(caller, nullptr, WNOHANG) == -1 && errno == ECHILD);
#else
            int status;
            assert(waitpid(caller, &status, 0) == caller && WIFEXITED(status));
            assert(WEXITSTATUS(status) == (ordinary ? EX_OSERR : 0));
#endif
            pid_t server = -1, init = -1;
            assert(owner.bindReported(server, init) == -ESRCH && server == -1 && init == -1);
            assert(owner.bindReported(server, init) == -EALREADY);
            assert(owner.retireIfStopped() == -ESRCH && !owner.hasInputs());
            finishRequest();
        }
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
        begin(owner);
        // Reap the child through sd-event, then lose the requester before
        // wait can publish that otherwise successful exit.
        SupervisorEvent::RuntimeCaller raced(loop);
        const pid_t exited = release(&raced, true);
        assert(sd_event_run(loop, 2000000) > 0);
        assert(waitpid(exited, nullptr, WNOHANG) == -1 && errno == ECHILD);
        disconnectRequest();
        siginfo_t stale{};
        assert(raced.wait(stale) == -ECANCELED && !stale.si_pid);
        assert(owner.retireIfStopped() == -ECANCELED && !owner.hasInputs());
        finishRequest();
        begin(owner);
        SupervisorEvent::RuntimeCaller stopping(loop);
        const pid_t live = release(&stopping, false);
        assert(sd_event_exit(loop, 0) >= 0);
        siginfo_t stopped{};
        assert(stopping.wait(stopped) == -ESHUTDOWN && !stopped.si_pid);
        assert(waitpid(live, nullptr, WNOHANG) == -1 && errno == ECHILD);
        assert(owner.retireIfStopped() == -ESRCH && !owner.hasInputs());
        finishRequest();
        sd_event_unref(loop);
        assert(!sigprocmask(SIG_SETMASK, &saved, nullptr));
#endif
        assert(!unlinkat(dir.fd(), SupervisorEndpoint::socketName, 0) && !rmdir(directory));
        return 0;
    }
    ExternalSupervisor::LaunchAuthority::CallerWatch* reaper = nullptr;
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
    sigset_t signals, original;
    sigemptyset(&signals);
    sigaddset(&signals, SIGCHLD);
    assert(!sigprocmask(SIG_BLOCK, &signals, &original));
    sd_event* loop = nullptr;
    sd_event_source* sourceWatch = nullptr;
    assert(sd_event_new(&loop) >= 0);
    pid_t expectedCaller = -1;
    SupervisorEvent::CallerWatch childWatch(loop, sourceWatch,
        [](sd_event_source* source, const siginfo_t* info, void* data) {
            assert(info->si_pid == *static_cast<pid_t*>(data));
            assert(info->si_code == CLD_EXITED && info->si_status == 0);
            return sd_event_exit(sd_event_source_get_event(source), 0);
        }, &expectedCaller);
    reaper = &childWatch;
#endif
    if (!strcmp(testCase, "cancel")) {
        // Execute the selected native caller without a pathname. This
        // short-lived caller never enrolls. Its exit must permit a retry.
        auto selected = selection(1001, 1001);
        // Neither unrelated pin can execute the caller probe.
        selected->server = FD(open("/dev/null", O_PATH | O_CLOEXEC));
        selected->loader = FD(open("/dev/zero", O_PATH | O_CLOEXEC));
        assert(selected->server && selected->loader);
        ExternalSupervisor::LaunchAuthority isolated(alias(watched), std::move(selected));
        begin(isolated);
        const pid_t probe = isolated.createCaller(identity(), mldr_initial_image_validate, delivery);
        assert(probe >= 0);
        if (!probe) {
            assert(!prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0));
            assert(!setgroups(0, nullptr) && !setresgid(1001, 1001, 1001) && !setresuid(1001, 1001, 1001));
            assert(!syscall(SYS_close_range, 3U, ~0U, CLOSE_RANGE_CLOEXEC));
            assert(!clearenv() && !SupervisorInitialImage::exportForLoader(delivery.initialImage.fd()));
            char name[] = "memory-session", mode[] = "--ordinary-caller";
            char* arguments[] = {name, mode, nullptr};
            execveat(delivery.executable.fd(), "", arguments, environ, AT_EMPTY_PATH);
            _exit(126);
        }
        assert(!delivery);
        reap(probe);
        // The ordinary exec probe deliberately closes both report sockets.
        // Losing the caller consumes the transfer without publishing a pair.
        pid_t launcher = -1, child = -1;
        assert(isolated.bindReported(launcher, child) == -ESRCH);
        assert(launcher == -1 && child == -1 && !isolated);
        assert(isolated.bindReported(launcher, child) == -EALREADY);
        assert(isolated.bind({}) == -EPERM);
        assert(isolated.retireIfStopped() == -ESRCH && !isolated.hasInputs());
        finishRequest();
        begin(isolated, Intake::Discard);
        finishRequest();
    }
    begin(pending);
    if (!strcmp(testCase, "cancel")) {
        const auto expired = NativeWorkContext{}.withDeadline(NativeWorkContext::Clock::now());
        assert(pending.createCaller(identity(), mldr_initial_image_validate, delivery, false, expired) == -ETIMEDOUT);
        assert(!delivery && pending.hasInputs() && pending.listener() == watched);
        struct Stop { int error; char command = 0; };
        for (auto [expected, command] : {Stop{-EMFILE}, Stop{-ECANCELED}, Stop{-ENOMEM},
                                         Stop{-ECANCELED, 'D'}, Stop{-ECANCELED, 'S'}}) {
            struct Watch final : ExternalSupervisor::LaunchAuthority::CallerWatch {
                CallerWatch* delegate = nullptr;
                FD lifetime;
                int controlFd = -1;
                char command = 0;
                bool refuse = false, attempted = false, detached = false;
                int attach(const ExternalSupervisor::LaunchAuthority& owner) noexcept override {
                    assert(!attempted);
                    attempted = true;
                    if (refuse) return -EMFILE;
                    if (int error = owner.copyCallerLifetime(lifetime)) return error;
                    if (delegate) {
                        if (int error = delegate->attach(owner)) return error;
                    }
                    if (controlFd >= 0) {
                        sendValue(controlFd, command);
                        const short event = command == 'D' ? POLLRDHUP : POLLIN;
                        pollfd end{controlFd, event, 0};
                        assert(poll(&end, 1, 3000) == 1 && end.revents == event);
                    }
                    return 0;
                }
                void rollback() noexcept override {
                    siginfo_t status{};
                    assert(!detached && lifetime);
                    assert(!waitid(P_PIDFD, lifetime.fd(), &status, WEXITED | WNOHANG | WNOWAIT));
                    assert(!status.si_pid);
                    if (delegate) delegate->rollback();
                    lifetime = {};
                    detached = true;
                }
            } watch;
            watch.delegate = reaper;
            watch.refuse = expected == -EMFILE;
            watch.command = command;
            if (command) watch.controlFd = requestChannel.fd();
            // Observe only the gated caller. The requester is a separate child.
            NativeWorkContext stopAtRelease([&watch, &pending, expected = expected] {
                if (!watch.lifetime) return false;
                std::optional<ExternalSupervisor> nested;
                assert(pending.bind({}) == -EBUSY);
                assert(pending.enroll(nested) == -EBUSY && !nested);
                siginfo_t status{};
                assert(!waitid(P_PIDFD, watch.lifetime.fd(), &status, WEXITED | WNOHANG | WNOWAIT));
                assert(!status.si_pid);
                if (expected == -ENOMEM) throw std::bad_alloc{};
                // Only the retained request may cancel on disconnect or a second packet.
                return watch.controlFd < 0;
            });
            const pid_t stopped = pending.createCaller(identity(), mldr_initial_image_validate,
                delivery, false, stopAtRelease, &watch);
            if (!stopped) _exit(125);
            assert(watch.attempted && !watch.lifetime && watch.detached == !watch.refuse);
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
            assert(!sourceWatch);
#endif
            assert(stopped == expected && !delivery && !pending.hasInputs() && pending.listener() == watched);
            assert(waitpid(requester, nullptr, WNOHANG) == 0);
            // The supervisor never consumed a second request. Drain only
            // after retirement so the fixture peer still observes clean EOF.
            if (command == 'S')
                assert(receiveValue<char>(requestChannel.fd()) == SupervisorTransport::RequestLifetime::startMarker);
            finishRequest();
            assert(waitpid(-1, nullptr, WNOHANG) == -1 && errno == ECHILD);
            begin(pending);
        }
    }
    assert(pending.retainCaller(getpid(), {}) == -ENODATA);
    auto wrong = identity();
    ++wrong.uid;
    assert(pending.createCaller(std::move(wrong), mldr_initial_image_validate, delivery) == -ESTALE);
    auto mismatch = identity();
    if (mismatch.groups.empty()) mismatch.groups.push_back(1002);
    else mismatch.groups.back() = 1004;
    assert(pending.createCaller(std::move(mismatch), mldr_initial_image_validate, delivery) == -ESTALE);
    assert(!delivery && pending.hasInputs());
    assert(pending.createCaller(identity(), nullptr, delivery) == -EINVAL && !delivery);
    pid_t caller;
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
    if (repairEscrow()) {
        runtime.listen(groups);
        direct.emplace(runtime, Runtime::Caller::Profile::Observed);
        assert(*direct && !direct->observedSession() && !direct->enrolledObserver());
        caller = direct->create(mldr_initial_image_validate, delivery);
    } else
#endif
        caller = pending.createCaller(identity(), mldr_initial_image_validate, delivery, repairEscrow(), {}, reaper);
    assert(caller >= 0);
    if (!caller) {
        requestChannel = {};
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
        assert(!sourceWatch);
        sd_event_unref(loop);
        assert(!sigprocmask(SIG_SETMASK, &original, nullptr));
#endif
        assert(!pending && !pending.hasInputs() && pending.listener() == -1 && getppid() == service && getpid() != 1);
        assert(fcntl(delivery.initialImage.fd(), F_GETFD) == FD_CLOEXEC);
        assert(fcntl(delivery.executable.fd(), F_GETFD) == FD_CLOEXEC);
        assert((fcntl(delivery.executable.fd(), F_GETFL) & O_PATH) != 0);
        // Deliver only the selected snapshot and required child/control ends.
        // The listener and the private pre-exec release remain service-owned.
        snapshot.reset();
        for (int descriptor : {dir.fd(), image.fd(), source.fd(), start[1], reports[0]})
            assert(close(descriptor) == 0);
        assert(setgroups(groups.size(), groups.data()) == 0 && setresgid(1001, 1001, 1001) == 0 &&
            setresuid(1001, 1001, 1001) == 0 && prctl(PR_SET_DUMPABLE, 1) == 0);
        execStage(delivery.executable.fd(), service, delivery.initialImage.fd(),
            {start[0], commands[0], commands[1], targetReports[0], targetReports[1], reports[1],
             issuedNumbers[0], issuedNumbers[1], issuedNumbers[2]}, &delivery.server, delivery.child);
    }
    assert(!delivery && !pending && pending.listener() >= 3);
    assert(pending.retainCaller(caller, {}) == -EALREADY);
    assert(pending.createCaller(identity(), mldr_initial_image_validate, delivery) == -EALREADY && !delivery);
    for (int descriptor : {start[0], commands[0], reports[1], targetReports[0], targetReports[1]})
        assert(close(descriptor) == 0);
    Launch launch = receiveValue<Launch>(reports[0]);
    std::optional<ExternalSupervisor> local;
    ExternalSupervisor* session = nullptr;
    std::unique_ptr<Observer> detached;
    Observer* observer = nullptr;
    assert(pending.bind({}) == -EPERM);
    pid_t serverPid = -1, childPid = -1;
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
    if (direct) {
        siginfo_t unused{};
        assert(direct->wait(unused) == -EBUSY);
        okay(direct->enroll(serverPid, childPid), "enroll observed caller");
        assert(direct->enroll() == -ENODATA);
        session = direct->observedSession();
        observer = direct->enrolledObserver();
        assert(observer);
    } else {
        SupervisorEvent::ListenerWatch enrollment(pending, local);
        okay(enrollment.attach(loop), "watch enrollment listener");
        const auto handoff = enrollment.enrollReported(serverPid, childPid);
        assert(handoff.outcome == SupervisorEvent::ListenerWatch::Outcome::Enrolled);
        okay(handoff.status, "enroll launch");
        assert(!enrollment.takeResult());
    }
#else
    okay(pending.bindReported(serverPid, childPid), "bind launch processes");
    okay(pending.enroll(local), "enroll launch");
#endif
    if (local) session = &*local;
    assert(serverPid == launch.server && childPid == launch.target);
    assert(pending.bindReported(serverPid, childPid) == -EALREADY);
    if (!repairEscrow()) finishRequest();
    assert(session && !pending);
    std::optional<ExternalSupervisor> replaySession;
    assert(pending.enroll(replaySession) == -EALREADY && !replaySession);
    SupervisorEndpoint::NativeConnection retired;
    assert(SupervisorEndpoint::connectNative(launch.target, retired) == -ECONNREFUSED);
    assert(!retired.node && !retired.control);
    if (!repairEscrow()) assert(receiveValue<char>(reports[0]) == 'N');
    if (!observer) {
        if (repairEscrow()) assert(session->runtimeStatus() == -EAGAIN);
        okay(session->prepareMemoryObserver(detached), "prepare observer");
        observer = detached.get();
    }
    assert(!session->awaitingObserver());
    if (repairEscrow()) {
        assert(receiveValue<char>(reports[0]) == 'N');
#ifndef DSERVER_TEST_SUPERVISOR_EVENT
        finishRequest();
#endif
    } else sendValue(start[1], 'G');
    NativeWorkContext request;
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
    if (direct) request = direct->workContext();
#endif
    Observer::Generation firstExec, firstHeld;
    if (repairEscrow()) {
        okay(session->waitLoaderExec(*observer, firstExec, request), "selected loader");
        Observer::Generation replay;
        assert(session->waitLoaderExec(*observer, replay, request) == -EALREADY);
    } else assert(observer->waitExec(request, image.fd(), firstExec).succeeded());
    okay(observer->resume(firstExec), "resume initial exec");
    const Report first = receiveValue<Report>(reports[0]);
    struct stat sealed{}; assert(fstat(snapshot->descriptor(), &sealed) == 0);
    assert(first.device == sealed.st_dev && first.inode == sealed.st_ino && first.access == O_RDONLY);
    assert(first.seals == fcntl(snapshot->descriptor(), F_GET_SEALS));
    if (repairEscrow()) okay(session->holdForMemoryRequest(*observer, firstExec, firstHeld, request), "memory request");
    else assert(observer->hold(request, firstExec, image.fd(), firstHeld).succeeded());
    SupervisorCaptureBinding binding;
    int wrongWorker = 0;
    std::thread other([&] { wrongWorker = session->respondInitialMemory(*observer, firstHeld, binding, request); }); other.join();
    assert(wrongWorker == -EPERM);
    okay(session->respondInitialMemory(*observer, firstHeld, binding, request), "initial response");
    assert(binding.initialFor(launch.target) && binding.processIdentity == 42);
    assert(receiveValue<char>(reports[0]) == '1');
    sendValue(commands[1], 'E'); okay(observer->resume(firstHeld), "resume to replacement");
    Observer::Generation secondExec, secondHeld;
    if (repairEscrow()) {
        okay(session->waitLoaderExec(*observer, secondExec, request), "selected loader");
        Observer::Generation replay;
        assert(session->waitLoaderExec(*observer, replay, request) == -EALREADY);
    } else assert(observer->waitExec(request, image.fd(), secondExec).succeeded());
    okay(observer->resume(secondExec), "resume replacement exec");
    if (repairEscrow()) {
        Observer::Generation refused;
        assert(session->holdForMemoryRequest(*observer, firstExec, refused, request) == -ESTALE);
        assert(session->holdForMemoryRequest(*observer, secondExec, secondExec, request) == -EINVAL);
    }
    const Report second = receiveValue<Report>(reports[0]);
    assert(second.device == sealed.st_dev && second.inode == sealed.st_ino && second.access == O_RDONLY && second.seals == first.seals);
    if (repairEscrow()) okay(session->holdForMemoryRequest(*observer, secondExec, secondHeld, request), "memory request");
    else assert(observer->hold(request, secondExec, image.fd(), secondHeld).succeeded());
    okay(session->respondReplacementMemory(*observer, secondHeld, binding, request), "replacement response");
    assert(binding.replacementFor(launch.target, 42) && binding.imageSequence == 2);
    assert(receiveValue<char>(reports[0]) == '2');
    okay(observer->resume(secondHeld), "resume before standard exchange");
    auto resumed = secondHeld;
    SupervisorStandardProtocol::Binding standard{3, launch.target, 42, 2, 2, dserver_exec_startup_admit, 0};
    input = {}; output = {};
    ExternalSupervisor::IssuedStandards authority(grants);
    if (repairCase() && !lateIssue() && !pipeIssue() && strcmp(testCase, "repair-missing")) {
        auto expected = standard;
        if (!strcmp(testCase, "repair-wrong-binding")) {
            ++expected.attempt;
            assert(authority.retain(expected, std::move(controls)) == -EINVAL);
            // A well-formed issue for a different attempt must still fail at Confirm.
            ++expected.imageSequence;
        }
        okay(authority.retain(expected, std::move(controls)), "bind independently issued controls");
    }
    std::thread otherStandards([&] {
        wrongWorker = session->respondStandardsWithObserver(*observer, resumed, standard,
            ExternalSupervisor::StandardMode::PreserveExisting);
    }); otherStandards.join(); assert(wrongWorker == -EPERM);
    assert(session->respondStandardsWithObserver(*observer, resumed, standard,
        ExternalSupervisor::StandardMode::PreserveExisting, {}, nullptr, &resumed) == -EINVAL);
    Observer::Generation confirm;
    assert(session->respondStandardsWithObserver(*observer, resumed, standard,
        ExternalSupervisor::StandardMode::ObserveOnly, {}, nullptr, &confirm) == -EINVAL);
    standardsActive = true; failResume = !strcmp(testCase, "resume-fail");
    auto context = request.withCancellation([] { return (!strcmp(testCase, "cancel") || !strcmp(testCase, "repair-cancel")) && admitPublished; });
    // The responder consumes a ready Admit once. The loader can still be
    // arranging its original descriptors when the previous stop resumes.
    pollfd readyAdmit{session->replacement(), POLLIN, 0};
    assert(poll(&readyAdmit, 1, 2000) == 1 && readyAdmit.revents == POLLIN);
    const int result = session->respondStandardsWithObserver(*observer, resumed, standard,
        (lateIssue() || pipeIssue()) ? ExternalSupervisor::StandardMode::IssueStartupStreams :
        repairCase() ? ExternalSupervisor::StandardMode::RepairClosed : ExternalSupervisor::StandardMode::PreserveExisting,
        context, repairCase() ? &authority : nullptr, repairCase() ? &confirm : nullptr);
    standardsActive = false;
    if (!strcmp(testCase, "queued-exec")) assert(result == -ESTALE);
    else if (!strcmp(testCase, "cancel")) assert(result == -ECANCELED);
    else if (!strcmp(testCase, "resume-fail")) assert(result == -ESRCH && !failResume);
    else if (!strcmp(testCase, "repair-wrong-null") || !strcmp(testCase, "repair-wrong-binding")) assert(result == -ESTALE);
    else if (!strcmp(testCase, "repair-escrow-wrong-null")) assert(result == -ESTALE && authority.taken());
    else if (!strcmp(testCase, "repair-missing")) assert(result == -ENODATA);
    else if (!strcmp(testCase, "repair-cancel")) assert(result == -ECANCELED && authority.pending() && !authority.taken());
    else {
        okay(result, "owned standards"); assert(admitPublished);
        if (!strcmp(testCase, "retry")) assert(sendAttempts == 3);
        if (repairCase()) {
            // Successful repair must leave the same confirmed generation stopped
            // until its owner explicitly continues it. Admit cannot release it.
            assert(observer->resume(resumed) == -ESTALE);
            auto stale = standard;
            ++stale.attempt;
            ++stale.imageSequence;
            assert(session->verifyHeldRepair(*observer, stale, authority) == -ESTALE);
            okay(session->verifyHeldRepair(*observer, standard, authority), "verify held repair");
            okay(observer->resume(confirm), "resume confirmed repair");
            assert(session->verifyHeldRepair(*observer, standard, authority) == -ESTALE);
            resumed = confirm;
        }
        Observer::Generation finalHold;
        if (lateIssue() || pipeIssue()) {
            int status = session->holdRepairForCompletion(*observer, standard, authority, finalHold, request);
            if (changedAfterConfirm() || denied() || lostAck()) {
                if (lostAck()) assert(status == -EPIPE);
                else if (denied()) assert(status == -EPIPE || status == -EPROTO || status == -ECONNRESET);
                else assert(status == -ESTALE);
                assert(session->verifyHeldRepair(*observer, standard, authority) == -ESTALE);
            } else {
                okay(status, "completion stop");
                Observer::Generation replay;
                assert(session->holdRepairForCompletion(*observer, standard, authority, replay) == -ESTALE);
                okay(session->verifyHeldRepair(*observer, standard, authority), "completion recheck");
            }
        } else {
            assert(observer->hold(request, resumed, image.fd(), finalHold).succeeded());
            if (repairCase()) assert(session->verifyHeldRepair(*observer, standard, authority) == -ESTALE);
        }
        if (!changedAfterConfirm() && !denied() && !lostAck()) okay(observer->resume(finalHold), "resume after standards verification");
    }
    if (repairCase()) {
        NativeStandardSnapshot replay;
        if (!strcmp(testCase, "repair") || !strcmp(testCase, "repair-wrong-null"))
            assert(authority.take(standard, replay) == -EALREADY);
        authority.discard();
        assert(authority.take(standard, replay) == -EALREADY);
        assert(authority.retain(standard, {}) == -EALREADY);
        controls = {};
    }
    const bool failed = result != 0;
    assert(receiveValue<char>(reports[0]) == (failed ? 'F' : 'S'));
#ifdef DSERVER_TEST_SUPERVISOR_EVENT
    if (direct) {
        siginfo_t status{};
        okay(direct->wait(status), "retire observed caller");
        assert(status.si_pid == caller && status.si_code == CLD_EXITED && !status.si_status);
        assert(!direct->observedSession() && !direct->enrolledObserver());
        assert(direct->wait(status) == -ENODATA);
        context = {};
        request = {};
        finishRequest();
        assert(!unlinkat(dir.fd(), "start.sock", 0));
    } else {
        assert(observer->retire().succeeded());
        assert(sourceWatch);
        expectedCaller = caller;
        assert(sd_event_loop(loop) == 0);
        sd_event_source_unref(sourceWatch);
    }
    assert(waitpid(caller, nullptr, WNOHANG) == -1 && errno == ECHILD);
    sd_event_unref(loop);
    assert(!sigprocmask(SIG_SETMASK, &original, nullptr));
#else
    assert(observer->retire().succeeded());
    reap(caller);
#endif
    if (pipeIssue()) {
        assert(receiveValue<char>(outputPeer.fd()) == 'o');
        assert(receiveValue<char>(outputPeer.fd()) == 'e');
        char byte;
        assert(!read(outputPeer.fd(), &byte, 1));
        assert(signal(SIGPIPE, SIG_IGN) != SIG_ERR);
        assert(write(inputPeer.fd(), "x", 1) == -1 && errno == EPIPE);
    }
    struct stat current{};
    assert(fstatat(dir.fd(), SupervisorEndpoint::socketName, &current, AT_SYMLINK_NOFOLLOW) == 0);
    assert(bound.st_dev == current.st_dev && bound.st_ino == current.st_ino);
    assert(unlinkat(dir.fd(), SupervisorEndpoint::socketName, 0) == 0 && rmdir(directory) == 0);
    alarm(0); return 0;
}
