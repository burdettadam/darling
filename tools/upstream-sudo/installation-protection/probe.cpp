// SPDX-License-Identifier: GPL-3.0-or-later
// Fixed native control. No guest, arbitrary command, or caller-selected path.
#define _GNU_SOURCE 1
#include <darlingserver/guest-metadata.hpp>
#include <darlingserver/protected-installation.hpp>
#include <darlingserver/prefix-setup.hpp>
#include <darlingserver/kernel-overlay.hpp>
#include <cerrno>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <functional>
#include <grp.h>
#include <initializer_list>
#include <linux/capability.h>
#include <linux/magic.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdexcept>
#include <string>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

#include INSTALLATION_FIXTURE_INC

using DarlingServer::FD;
using namespace DarlingServer::Filesystem;
namespace DarlingServer::Config {
static std::string lowerPath;
static const std::string& libexecPath() { return lowerPath; }
}
static const char* setupDir;
// These complete production helpers are extracted, not reimplemented. Only
// their configured fixture endpoints differ from normal startup.
#include STARTUP_HELPERS_INC

static void require(bool value, const char* what) {
    if (!value) throw std::runtime_error(std::string(what) + ": " + std::strerror(errno));
}
static void record(const char* name, const char* result, int error = 0) {
    std::printf("{\"event\":\"%s\",\"result\":\"%s\",\"errno\":%d}\n", name, result, error);
    std::fflush(stdout);
}
static bool number(const char* text, unsigned& output) {
    if (!text || !*text) return false;
    unsigned long value = 0;
    for (const char* p = text; *p; ++p) {
        if (*p < '0' || *p > '9' || value > (UINT_MAX - unsigned(*p - '0')) / 10) return false;
        value = value * 10 + unsigned(*p - '0');
    }
    if (!value || value == UINT_MAX) return false;
    output = value;
    return true;
}
static void writeAll(int fd, const void* memory, size_t length) {
    auto bytes = static_cast<const char*>(memory);
    while (length) {
        ssize_t count = write(fd, bytes, length);
        if (count < 0 && errno == EINTR) continue;
        require(count > 0, "write fixed bytes");
        bytes += count; length -= count;
    }
}
static bool fixedBytes(int fd, const unsigned char* expected, size_t length) {
    std::vector<unsigned char> observed(length + 1);
    ssize_t count;
    do { count = pread(fd, observed.data(), observed.size(), 0); } while (count < 0 && errno == EINTR);
    return count == static_cast<ssize_t>(length) && !std::memcmp(observed.data(), expected, length);
}
static FD newFile(const std::string& path, const void* bytes, size_t length) {
    FD fd(open(path.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0644));
    require(fd.fd() >= 0 && fchmod(fd.fd(), 0644) == 0, "create fixed root file");
    writeAll(fd.fd(), bytes, length);
    return fd;
}
static FD newDirectory(const std::string& path, mode_t mode = 0755) {
    require(mkdir(path.c_str(), mode) == 0, "create fixed directory");
    FD fd(open(path.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    require(fd.fd() >= 0 && fchmod(fd.fd(), mode) == 0, "open fixed directory");
    return fd;
}
static void closeOthers(std::initializer_list<int> keep) {
    DIR* directory = opendir("/proc/self/fd");
    require(directory != nullptr, "enumerate own descriptors");
    std::vector<int> closeList;
    for (;;) {
        errno = 0;
        dirent* item = readdir(directory);
        if (!item) {
            int error = errno;
            if (error) {
                closedir(directory);
                errno = error;
                require(false, "complete descriptor enumeration");
            }
            break;
        }
        char* end = nullptr;
        long value = std::strtol(item->d_name, &end, 10);
        if (!end || *end || value < 3 || value == dirfd(directory)) continue;
        bool retained = false;
        for (int fd : keep) if (fd == value) retained = true;
        if (!retained) closeList.push_back(value);
    }
    require(closedir(directory) == 0, "close descriptor enumeration");
    for (int fd : closeList) require(close(fd) == 0, "close inherited setup descriptor");
}
static bool waitChild(pid_t child) {
    FD lifetime(syscall(SYS_pidfd_open, child, 0));
    if (lifetime.fd() < 0) {
        int status = 0;
        pid_t waited;
        do { waited = waitpid(child, &status, WNOHANG); } while (waited < 0 && errno == EINTR);
        if (waited == child) return WIFEXITED(status) && WEXITSTATUS(status) == 0;
        if (waited == 0) {
            // This single-threaded supervisor still owns an unreaped child;
            // its PID cannot be recycled before this supervisor reaps it.
            kill(child, SIGKILL);
            do { waited = waitpid(child, &status, 0); } while (waited < 0 && errno == EINTR);
        }
        return false;
    }
    pollfd event{lifetime.fd(), POLLIN, 0};
    int polled;
    do { polled = poll(&event, 1, 8000); } while (polled < 0 && errno == EINTR);
    bool ready = polled == 1 && (event.revents & POLLIN);
    if (!ready) syscall(SYS_pidfd_send_signal, lifetime.fd(), SIGKILL, nullptr, 0);
    int status = 0;
    pid_t waited;
    do { waited = waitpid(child, &status, 0); } while (waited < 0 && errno == EINTR);
    return ready && waited == child && WIFEXITED(status) && WEXITSTATUS(status) == 0;
}
static void ordinary(uid_t uid, gid_t gid, pid_t parent) {
    require(setgroups(0, nullptr) == 0, "drop supplementary groups");
    require(prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0, 0, 0) == 0, "clear ambient capabilities");
    for (int cap = 0; cap <= CAP_LAST_CAP; ++cap)
        require(prctl(PR_CAPBSET_DROP, cap, 0, 0, 0) == 0, "drop capability bounding set");
    require(setresgid(gid, gid, gid) == 0 && setresuid(uid, uid, uid) == 0, "permanent ordinary IDs");
    require(prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == 0, "disable new native privilege");
    require(prctl(PR_SET_PDEATHSIG, SIGKILL, 0, 0, 0) == 0 && getppid() == parent, "bind reader lifetime");
    require(ProtectedInstallation::environment() == 0, "ordinary identity/capability environment");
}

struct Fixture {
    enum class PayloadCheck { Absent, Matching, ChangedSource };
    std::string base, staging;
    FD lower, prefix, work, catalogs, directory, temporary, file, catalog, manifest, payloads, merged, mountedLower;
    StartupDirectories startup;
    bool mounted = false, idmapped = false;
    Fixture(uid_t uid, gid_t gid) {
        FD parent(open("/usr/lib", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
        struct stat native{}; struct statfs filesystem{};
        require(parent.fd() >= 0 && fstat(parent.fd(), &native) == 0 && fstatfs(parent.fd(), &filesystem) == 0,
            "observe fixed /usr/lib parent");
        std::printf("{\"event\":\"fixture-parent\",\"path\":\"/usr/lib\",\"uid\":%u,\"gid\":%u,"
            "\"mode\":%u,\"filesystem_magic\":%llu}\n", native.st_uid, native.st_gid,
            static_cast<unsigned>(native.st_mode), static_cast<unsigned long long>(filesystem.f_type));
        if (native.st_uid != 0 || (native.st_mode & 0022)) {
            errno = EPERM;
            require(false, "fixed /usr/lib parent must be protected");
        }
        if (filesystem.f_type != EXT4_SUPER_MAGIC) {
            errno = ENOTSUP;
            require(false, "fixed /usr/lib parent must use supported ext backing");
        }
        char name[] = "/usr/lib/darling-installation-protection-XXXXXX";
        require(mkdtemp(name) != nullptr, "create fresh fixed root");
        base = name;
        require(chmod(base.c_str(), 0755) == 0, "allow ordinary fixture traversal");
        std::printf("{\"event\":\"fixture\",\"path\":\"%s\"}\n", base.c_str());
        lower = newDirectory(base + "/lower");
        prefix = newDirectory(base + "/prefix", 0700);
        work = newDirectory(base + "/work", 0700);
        require(fchown(prefix.fd(), uid, gid) == 0 && fchown(work.fd(), uid, gid) == 0,
            "ordinary-owned prefix and overlay work directory");
        catalogs = newDirectory(base + "/catalogs");
        directory = newDirectory(base + "/lower/private");
        temporary = newDirectory(base + "/lower/private/tmp", 01777);
        newDirectory(base + "/idmapped");
        file = newFile(base + "/lower/private/file", fixed_payload_bytes, sizeof(fixed_payload_bytes));
        newFile(base + "/lower/private/tmp/child", fixed_payload_bytes, sizeof(fixed_payload_bytes));
        require(link((base + "/lower/private/file").c_str(), (base + "/lower/alias").c_str()) == 0 &&
            symlink("private/file", (base + "/lower/link").c_str()) == 0, "fixed alias/link");
        catalog = newFile(base + "/catalogs/core.json", fixture_catalog, sizeof(fixture_catalog));
        manifest = newFile(base + "/catalogs/generation.manifest", fixture_manifest, sizeof(fixture_manifest));
        staging = base + "/staging";
        setupDir = staging.c_str();
        DarlingServer::Config::lowerPath = base + "/lower";
        int binding = 0;
        merged = FD(mountOverlayfs(prefix.fd(), work.fd(), &mountedLower, &binding));
        require(merged.fd() >= 0 && mountedLower.fd() >= 0 && binding == 0, "actual production overlay assembly");
        mounted = true;
        require(fstatfs(merged.fd(), &filesystem) == 0 && filesystem.f_type == OVERLAYFS_SUPER_MAGIC,
            "actual kernel overlay result");
        startup = StartupDirectories::captureRootKernelOverlay(mountedLower.fd(), merged.fd());
        require(startup.available(), "capture actual lower/merged pair");
        require(fstatfs(lower.fd(), &filesystem) == 0 && fstat(lower.fd(), &native) == 0,
            "observe actual native lower backing");
        std::printf("{\"event\":\"native-backing\",\"filesystem_magic\":%llu,\"block_size\":%llu,"
            "\"device\":%llu,\"lower_uid\":%u,\"lower_gid\":%u,\"ordinary_upper_uid\":%u,\"ordinary_upper_gid\":%u}\n",
            static_cast<unsigned long long>(filesystem.f_type), static_cast<unsigned long long>(filesystem.f_bsize),
            static_cast<unsigned long long>(native.st_dev), native.st_uid, native.st_gid, uid, gid);
        record("kernel-overlay-capture", "PASS");
    }
    void inputs(const unsigned char* bytes, size_t length, const unsigned char* manifestBytes, size_t manifestLength) {
        require(lseek(catalog.fd(), 0, SEEK_SET) == 0 && ftruncate(catalog.fd(), 0) == 0 &&
            lseek(manifest.fd(), 0, SEEK_SET) == 0 && ftruncate(manifest.fd(), 0) == 0, "replace held catalog bytes");
        writeAll(catalog.fd(), bytes, length); writeAll(manifest.fd(), manifestBytes, manifestLength);
        require(fsync(catalog.fd()) == 0 && fsync(manifest.fd()) == 0, "finish fixed catalog update");
    }
    void payloadRecord(const unsigned char* bytes, size_t length) {
        if (payloads.fd() < 0) {
            payloads = newFile(base + "/catalogs/payloads.manifest", bytes, length);
        } else {
            require(lseek(payloads.fd(), 0, SEEK_SET) == 0 && ftruncate(payloads.fd(), 0) == 0,
                "replace held payload record bytes");
            writeAll(payloads.fd(), bytes, length);
        }
        require(fsync(payloads.fd()) == 0, "finish fixed payload record update");
    }
    void sourceByte(unsigned char byte) {
        struct stat before{}, after{};
        require(fstat(file.fd(), &before) == 0 && pwrite(file.fd(), &byte, 1, 0) == 1 &&
            fsync(file.fd()) == 0 && fstat(file.fd(), &after) == 0 &&
            before.st_dev == after.st_dev && before.st_ino == after.st_ino && before.st_size == after.st_size,
            "change only the held native source byte");
    }
    bool payloadCheck(InstallationDeclarations& declarations, const DeclaredObject& held, PayloadCheck expected) {
        if (expected == PayloadCheck::Absent) return !declarations.payloadGeneration();
        require(declarations.payloadGeneration() != nullptr, "protected payload record available");
        // Open after permanent privilege dropping. No privileged read-open
        // descriptor survives into this caller, and capture must match this
        // ordinary description to the already retained declared object.
        FD readable(openat(startup.installedLower()->descriptor(), "private/file",
            O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK));
        require(readable.fd() >= 0, "ordinary native payload open");
        auto snapshot = declarations.snapshot();
        CapturedPayload copy;
        if (expected == PayloadCheck::ChangedSource) {
            std::vector<unsigned char> changed(fixed_payload_bytes, fixed_payload_bytes + sizeof(fixed_payload_bytes));
            changed[0] = '!';
            return fixedBytes(readable.fd(), changed.data(), changed.size()) &&
                declarations.capturePayload(readable.fd(), snapshot, copy) == -ESTALE &&
                copy.bytes().descriptor() < 0 && !copy.source().snapshot() && !copy.payloadGeneration();
        }
        require(lseek(readable.fd(), 3, SEEK_SET) == 3, "set ordinary source offset");
        require(declarations.capturePayload(readable.fd(), snapshot, copy) == 0,
            "capture protected installer-matching payload");
        bool same = false;
        require(copy.source().protectedInput() && copy.source().snapshot() == snapshot &&
            copy.source().matches(held.object().descriptor(), same) == 0 && same &&
            copy.payloadGeneration() && *copy.payloadGeneration() == *declarations.payloadGeneration() &&
            copy.contentDigest() && copy.size() == sizeof(fixed_payload_bytes) &&
            lseek(readable.fd(), 0, SEEK_CUR) == 3, "retain exact protected source and content binding");
        int descriptor = copy.bytes().descriptor();
        require((fcntl(descriptor, F_GETFL) & O_ACCMODE) == O_RDONLY &&
            copy.bytes().matches(readable.fd(), same) == 0 && !same &&
            fixedBytes(descriptor, fixed_payload_bytes, sizeof(fixed_payload_bytes)),
            "separate read-only copied bytes from mutable native source");
        constexpr int requiredSeals = F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL;
        int seals = fcntl(descriptor, F_GET_SEALS);
        require(seals >= 0 && (seals & requiredSeals) == requiredSeals, "all immutable-copy seals present");
        // This reopen is only the ordinary caller's newly created sealed copy,
        // never the original installation object. A writable description must
        // still be unable to change bytes or length because of the seals.
        FD writeCopy(open(("/proc/self/fd/" + std::to_string(descriptor)).c_str(), O_RDWR | O_CLOEXEC));
        require(writeCopy.fd() >= 0 && copy.bytes().matches(writeCopy.fd(), same) == 0 && same,
            "open writable description of the same sealed copy");
        const unsigned char changed = '!';
        errno = 0;
        require(pwrite(writeCopy.fd(), &changed, 1, 0) == -1 && errno == EPERM, "sealed copy rejects byte write");
        errno = 0;
        require(ftruncate(writeCopy.fd(), sizeof(fixed_payload_bytes) + 1) == -1 && errno == EPERM,
            "sealed copy rejects growth");
        errno = 0;
        require(ftruncate(writeCopy.fd(), sizeof(fixed_payload_bytes) - 1) == -1 && errno == EPERM,
            "sealed copy rejects shrinkage");
        declarations = InstallationDeclarations{};
        return copy.source().snapshot() == snapshot && copy.source().protectedInput() &&
            fixedBytes(descriptor, fixed_payload_bytes, sizeof(fixed_payload_bytes)) &&
            fixedBytes(readable.fd(), fixed_payload_bytes, sizeof(fixed_payload_bytes));
    }
    bool reader(const char* name, uid_t uid, gid_t gid, int expectedError = 0, int extra = -1,
            PayloadCheck payload = PayloadCheck::Absent) {
        std::fflush(nullptr);
        pid_t parent = getpid(), child = fork();
        require(child >= 0, "fork ordinary native reader");
        if (!child) {
            alarm(10);
            try {
                closeOthers({startup.installedLower()->descriptor(), startup.assembledPrefix()->descriptor(), extra});
                ordinary(uid, gid, parent);
                if (extra >= 0) {
                    int error = ProtectedInstallation::unmappedMount(extra);
                    record(name, error == -ENOTSUP ? "PASS" : "FAIL", error);
                    _exit(error == -ENOTSUP ? 0 : 1);
                }
                auto result = InstallationDeclarations::load(startup, (base + "/catalogs").c_str());
                bool okay = expectedError ? result.state() == InstallationDeclarations::State::Unavailable &&
                    result.nativeError() == expectedError && !result.generation() && !result.payloadGeneration() :
                    result.state() == InstallationDeclarations::State::ProtectedSnapshot && result.nativeError() == 0 &&
                    result.generation() && result.size() == 5;
                if (!expectedError && okay) {
                    DeclaredObject held, temporaryNode, alias, member;
                    bool same = false;
                    okay = result.bind("private/file", held) == 0 && held.protectedInput() && held.generation() &&
                        held.declaration().uid == 123 && held.declaration().gid == 456 && held.declaration().mode == 0600 &&
                        result.bind("private/tmp", temporaryNode) == 0 && temporaryNode.protectedInput() &&
                        result.bind("alias", alias) == 0 && alias.matches(held.object().descriptor(), same) == 0 && same;
                    auto snapshot = result.snapshot();
                    okay = okay && snapshot && result.lookup(held.object().descriptor(), snapshot, member) == 0 &&
                        member.snapshot() == snapshot && member.protectedInput() &&
                        member.matches(held.object().descriptor(), same) == 0 && same &&
                        result.lookup(startup.assembledPrefix()->descriptor(), snapshot, member) == -ENOENT &&
                        member.snapshot() == snapshot;
                    Object childObject;
                    okay = okay && ProtectedInstallation::object(temporaryNode.object().descriptor()) == -EPERM &&
                        ProtectedInstallation::directoryHierarchy(temporaryNode.object().descriptor()) == -EPERM &&
                        ProtectedInstallation::openObject(startup.installedLower()->descriptor(), "private/tmp/child", childObject) == -EPERM &&
                        ProtectedInstallation::object(startup.assembledPrefix()->descriptor()) == -ENOTSUP;
                    okay = okay && payloadCheck(result, held, payload);
                }
                record(name, okay ? "PASS" : "FAIL", result.nativeError());
                _exit(okay ? 0 : 1);
            } catch (const std::exception& failure) {
                std::fprintf(stderr, "reader %s: %s\n", name, failure.what());
                record(name, "FAIL", errno); _exit(1);
            }
        }
        bool okay = waitChild(child);
        if (!okay) record("reader-exit", "FAIL");
        return okay;
    }
    bool cleanup() {
        startup.reset(); merged = FD(); mountedLower = FD();
        bool okay = true;
        if (idmapped) { if (umount((base + "/idmapped").c_str())) okay = false; else idmapped = false; }
        if (mounted) { if (umount((base + "/prefix").c_str())) okay = false; else mounted = false; }
        if (!okay) { record("cleanup", "FAIL", errno); return false; }
        // Fixed entries only. Unexpected data makes cleanup fail; no recursion,
        // wildcard, lazy unmount, shell, or broader fallback is available.
        for (const char* entry : {"lower/private/file", "lower/private/tmp/child", "lower/alias", "lower/link",
                "catalogs/core.json", "catalogs/generation.manifest", "catalogs/payloads.manifest"})
            if (unlink((base + "/" + entry).c_str()) && errno != ENOENT) okay = false;
        for (const char* entry : {"lower/private/tmp", "lower/private", "lower", "catalogs", "prefix", "work/work", "work/index",
                "work", "staging/merged", "staging", "idmapped"})
            if (rmdir((base + "/" + entry).c_str()) && errno != ENOENT) okay = false;
        if (rmdir(base.c_str())) okay = false;
        struct stat absent{};
        if (lstat(base.c_str(), &absent) == 0 || errno != ENOENT) okay = false;
        record("cleanup", okay ? "PASS" : "FAIL", okay ? 0 : errno);
        return okay;
    }
};

static int idmappedClone(Fixture& fixture, uid_t uid) {
#if !defined(SYS_open_tree) || !defined(SYS_mount_setattr) || !defined(SYS_move_mount) || !defined(MOUNT_ATTR_IDMAP)
    (void)fixture; (void)uid; return -ENOSYS;
#else
    int ready[2], gate[2];
    require(pipe2(ready, O_CLOEXEC) == 0 && pipe2(gate, O_CLOEXEC) == 0, "idmap namespace pipes");
    FD readyRead(ready[0]), readyWrite(ready[1]), gateRead(gate[0]), gateWrite(gate[1]);
    pid_t parent = getpid(), child = fork();
    require(child >= 0, "idmap namespace child");
    if (!child) {
        alarm(8);
        try {
            closeOthers({readyWrite.fd(), gateRead.fd()});
            require(prctl(PR_SET_PDEATHSIG, SIGKILL, 0, 0, 0) == 0 && getppid() == parent, "idmap namespace lifetime");
            int error = unshare(CLONE_NEWUSER) == 0 ? 0 : errno;
            writeAll(readyWrite.fd(), &error, sizeof(error));
            if (!error) {
                // The parent releases this namespace owner only by closing
                // its write end. Signals do not release the gate, and data
                // is not a valid completion message for this fixed protocol.
                char unexpected;
                ssize_t amount;
                do { amount = read(gateRead.fd(), &unexpected, 1); } while (amount < 0 && errno == EINTR);
                if (amount > 0) errno = EPROTO;
                require(amount == 0, "namespace release pipe EOF");
            }
            _exit(0);
        } catch (...) { _exit(1); }
    }
    readyWrite = FD(); gateRead = FD();
    int failure = EIO;
    ssize_t amount = read(readyRead.fd(), &failure, sizeof(failure));
    if (amount != sizeof(failure)) failure = EIO;
    FD namespaceFd, tree;
    if (!failure) {
        const std::string proc = "/proc/" + std::to_string(child);
        auto map = [&](const char* name, const std::string& bytes) {
            FD target(open((proc + name).c_str(), O_WRONLY | O_CLOEXEC));
            if (target.fd() < 0) return errno;
            if (write(target.fd(), bytes.data(), bytes.size()) != static_cast<ssize_t>(bytes.size())) return errno ? errno : EIO;
            return 0;
        };
        failure = map("/setgroups", "deny\n");
        if (!failure) failure = map("/uid_map", "0 " + std::to_string(uid) + " 1\n");
        if (!failure) failure = map("/gid_map", "0 0 1\n");
        if (!failure) {
            namespaceFd = FD(open((proc + "/ns/user").c_str(), O_RDONLY | O_CLOEXEC));
            if (namespaceFd.fd() < 0) failure = errno;
        }
        if (!failure) {
            tree = FD(syscall(SYS_open_tree, AT_FDCWD, (fixture.base + "/lower").c_str(), OPEN_TREE_CLONE | OPEN_TREE_CLOEXEC));
            if (tree.fd() < 0) failure = errno;
        }
        if (!failure) {
            mount_attr attributes{};
            attributes.attr_set = MOUNT_ATTR_IDMAP;
            attributes.userns_fd = namespaceFd.fd();
            if (syscall(SYS_mount_setattr, tree.fd(), "", AT_EMPTY_PATH, &attributes, sizeof(attributes))) failure = errno;
        }
        if (!failure) {
            if (syscall(SYS_move_mount, tree.fd(), "", AT_FDCWD, (fixture.base + "/idmapped").c_str(), MOVE_MOUNT_F_EMPTY_PATH)) failure = errno;
            else fixture.idmapped = true;
        }
    }
    gateWrite = FD();
    if (!waitChild(child)) return -EIO;
    if (failure) return -failure;
    // The caller owns this path-only duplicate; it is the only additional
    // reference retained by the ordinary detector child.
    int result = fcntl(tree.fd(), F_DUPFD_CLOEXEC, 3);
    return result < 0 ? -errno : result;
#endif
}

int main(int argc, char** argv) {
    unsigned uid = 0, gid = 0, sudoUid = 0, sudoGid = 0;
    if (argc != 3 || !number(argv[1], uid) || !number(argv[2], gid) || getuid() != 0 || geteuid() != 0 ||
        !number(std::getenv("SUDO_UID"), sudoUid) || !number(std::getenv("SUDO_GID"), sudoGid) || uid != sudoUid || gid != sudoGid) {
        std::fputs("refused: fixed sudo control requires the invoking ordinary UID and GID only\n", stderr);
        return 2;
    }
    alarm(60);
    try {
        // The supervisor owns every wait. In particular, do not inherit
        // SIG_IGN/SA_NOCLDWAIT: the pidfd-open failure path needs an exited
        // child to retain its PID until this supervisor reaps it.
        struct sigaction childAction{};
        childAction.sa_handler = SIG_DFL;
        require(sigemptyset(&childAction.sa_mask) == 0 && sigaction(SIGCHLD, &childAction, nullptr) == 0,
            "retain waitable native children");
        require(unshare(CLONE_NEWNS) == 0 && mount(nullptr, "/", nullptr, MS_REC | MS_PRIVATE, nullptr) == 0,
            "private native mount namespace");
        Fixture fixture(uid, gid);
        bool okay = fixture.reader("protected-root-snapshot-and-final-directory", uid, gid);
        require(fchown(fixture.catalog.fd(), uid, gid) == 0, "ordinary-owned catalog case");
        okay = fixture.reader("ordinary-owned-catalog", uid, gid, -EPERM) && okay;
        require(fchown(fixture.catalog.fd(), 0, 0) == 0, "restore catalog owner");
        require(fchown(fixture.file.fd(), uid, gid) == 0, "ordinary-owned lower file case");
        okay = fixture.reader("ordinary-owned-payload-node", uid, gid, -EPERM) && okay;
        require(fchown(fixture.file.fd(), 0, 0) == 0, "restore lower file owner");
        require(fchmod(fixture.directory.fd(), 0777) == 0, "writable intermediate case");
        okay = fixture.reader("writable-intermediate-parent", uid, gid, -EPERM) && okay;
        require(fchmod(fixture.directory.fd(), 0755) == 0, "restore intermediate protection");
        require(fchmod(fixture.lower.fd(), 0777) == 0, "writable lower case");
        okay = fixture.reader("writable-lower-root", uid, gid, -EPERM) && okay;
        require(fchmod(fixture.lower.fd(), 0755) == 0, "restore lower protection");
        require(fchmod(fixture.catalogs.fd(), 0777) == 0, "writable catalog directory case");
        okay = fixture.reader("writable-catalog-directory", uid, gid, -EPERM) && okay;
        require(fchmod(fixture.catalogs.fd(), 0755) == 0, "restore catalog protection");
        fixture.inputs(descendant_catalog, sizeof(descendant_catalog), descendant_manifest, sizeof(descendant_manifest));
        okay = fixture.reader("declared-child-through-writable-directory", uid, gid, -EPERM) && okay;
        fixture.inputs(conflict_catalog, sizeof(conflict_catalog), conflict_manifest, sizeof(conflict_manifest));
        okay = fixture.reader("conflicting-held-hardlink-declarations", uid, gid, -EINVAL) && okay;
        fixture.inputs(fixture_catalog, sizeof(fixture_catalog), fixture_manifest, sizeof(fixture_manifest));
        fixture.payloadRecord(fixture_payloads, sizeof(fixture_payloads));
        okay = fixture.reader("protected-payload-sealed-copy", uid, gid, 0, -1,
            Fixture::PayloadCheck::Matching) && okay;
        require(fchown(fixture.payloads.fd(), uid, gid) == 0, "ordinary-owned payload record case");
        okay = fixture.reader("ordinary-owned-payload-record", uid, gid, -EPERM) && okay;
        require(fchown(fixture.payloads.fd(), 0, 0) == 0, "restore payload record owner");
        require(fchmod(fixture.payloads.fd(), 0666) == 0, "writable payload record case");
        okay = fixture.reader("writable-payload-record", uid, gid, -EPERM) && okay;
        require(fchmod(fixture.payloads.fd(), 0644) == 0, "restore payload record mode");
        static const unsigned char malformed[] = "{}\n";
        fixture.payloadRecord(malformed, sizeof(malformed) - 1);
        okay = fixture.reader("malformed-payload-record", uid, gid, -EINVAL) && okay;
        fixture.payloadRecord(descendant_payloads, sizeof(descendant_payloads));
        okay = fixture.reader("mismatched-payload-generation", uid, gid, -ESTALE) && okay;
        fixture.payloadRecord(fixture_payloads, sizeof(fixture_payloads));
        fixture.sourceByte('!');
        record("native-payload-byte-change", "PASS");
        okay = fixture.reader("changed-native-payload-refused", uid, gid, 0, -1,
            Fixture::PayloadCheck::ChangedSource) && okay;
        fixture.sourceByte(fixed_payload_bytes[0]);
        okay = fixture.reader("restored-protected-payload-sealed-copy", uid, gid, 0, -1,
            Fixture::PayloadCheck::Matching) && okay;
        int mapped = idmappedClone(fixture, uid);
        if (mapped >= 0) {
            FD map(mapped);
            okay = fixture.reader("idmapped-native-mount-refused", uid, gid, 0, map.fd()) && okay;
        } else if (mapped == -ENOSYS || mapped == -EOPNOTSUPP || mapped == -EINVAL || mapped == -EPERM || mapped == -EACCES) {
            record("idmapped-native-mount-refused", "NOT_RUN", mapped);
        } else { record("idmapped-native-mount-refused", "FAIL", mapped); okay = false; }
        record("fuse-specific-mount-refused", "NOT_RUN", -ENOTSUP);
        int remaining = 0;
        bool reaped = waitpid(-1, &remaining, WNOHANG) == -1 && errno == ECHILD;
        record("all-native-children-reaped", reaped ? "PASS" : "FAIL");
        okay = reaped && okay;
        okay = fixture.cleanup() && okay;
        record("native-installation-protection", okay ? "PASS" : "FAIL");
        return okay ? 0 : 1;
    } catch (const std::exception& failure) {
        std::fprintf(stderr, "fixed native control failed: %s\n", failure.what());
        record("native-installation-protection", "FAIL", errno);
        // Namespace destruction releases scoped mounts. Unknown/incomplete
        // setup paths are deliberately not removed through broad cleanup.
        return 1;
    }
}
