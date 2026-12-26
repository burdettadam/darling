// SPDX-License-Identifier: GPL-3.0-or-later
// Disposable installed-image check. No guest, RPC, or installation pointer.
#include "cli-startup.hpp"
#include <darlingserver/startup-filesystem.hpp>
#include <darlingserver/legacy-lower-projection.hpp>
#include <darlingserver/startup-composefs-coordinator.hpp>
#include <darlingserver/startup-readiness.hpp>
#include <sys/wait.h>
#include <sys/syscall.h>
#include <climits>
#include <charconv>
#include <cstdio>
#include <cstring>
#include <string_view>
#include <sys/prctl.h>
#include <sys/resource.h>

using namespace DarlingServer;
using namespace DarlingServer::Filesystem;

static bool number(std::string_view value, unsigned& out) {
    auto end = value.data() + value.size();
    auto parsed = std::from_chars(value.data(), end, out);
    return parsed.ec == std::errc{} && parsed.ptr == end && out && out != UINT32_MAX;
}

static bool hex(std::string_view text, size_t length) {
    return text.size() == length && text.find_first_not_of("0123456789abcdef") == text.npos;
}

static int fail(const char* stage, int error) {
    std::fprintf(stderr, "CLI startup check failed at %s (%d)\n", stage, error);
    return 1;
}

static int verify(int argc, char** argv, const CliStartupCheck::InstalledFiles* installed) {
    unsigned uid{}, gid{}, entries{};
    if (argc != 7 || !number(argv[1], uid) || !number(argv[2], gid) ||
        !number(argv[3], entries) || entries > InstallationDeclarations::maxEntries ||
        !hex(argv[5], 32) || !hex(argv[6], 64)) return 64;
    std::string store(argv[4]);
    const std::string prefix = "/root/darling-native-cli.";
    if (store.size() != prefix.size() + 8 || store.compare(0, prefix.size(), prefix) ||
        store.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", prefix.size())
            != std::string::npos) return 64;
    ProtectedGenerationSelection selection;
    selection.identifier = argv[5];
    for (auto& byte : selection.manifestDigest) {
        const auto offset = 2 * (&byte - selection.manifestDigest.data());
        const char* begin = argv[6] + offset;
        if (std::from_chars(begin, begin + 2, byte, 16).ec != std::errc{}) return 64;
    }
    const auto generation = store + "/store/generation-" + selection.identifier;
    if (getuid() || getgid() || geteuid() || getegid()) return fail("native preflight", -EPERM);
    // Production holds a descriptor per entry plus catalogs and ancestors.
    struct rlimit limits{};
    if (getrlimit(RLIMIT_NOFILE, &limits)) return fail("descriptor limit", -errno);
    const rlim_t needed = entries + InstallationDeclarations::maxCatalogs + 256;
    if (limits.rlim_cur < needed) {
        limits.rlim_cur = needed;
        if (setrlimit(RLIMIT_NOFILE, &limits)) return fail("descriptor budget", -errno);
    }
    if (prctl(PR_SET_DUMPABLE, 0UL, 0UL, 0UL, 0UL)) return fail("confinement", -errno);
    Object lower;
    LegacyProjectionRoot proof;
    {
        const std::string path = installed ? "/usr/libexec/darling" : store + "/lower";
        FD fd(open(path.c_str(), O_PATH | O_NOFOLLOW | O_DIRECTORY | O_CLOEXEC));
        if (fd.fd() < 0) return fail("projection open", -errno);
        if (int err = Object::pin(fd.fd(), lower)) return fail("projection pin", err);
        if (int err = LegacyProjectionRoot::capture(lower, proof)) return fail("projection mount", err);
    }
    StartupProtectedGeneration captured;
    if (int err = StartupProtectedGeneration::captureAndDrop(generation.c_str(), selection,
            uid, gid, {}, captured)) return fail("capture", err);
    // This child only exercises the normal post-drop readiness protocol.
    // Discard the inherited generation pins before making any observation.
    int pair[2];
    if (socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, pair)) return fail("socketpair", -errno);
    FD parent(pair[0]), peer(pair[1]);
    if (int err = enableStartupCredentials(parent.fd())) return fail("credentials", err);
    pid_t pid = fork();
    if (pid < 0) return fail("fork", -errno);
    if (!pid) {
        if (dup2(peer.fd(), 3) < 0 || syscall(SYS_close_range, 4U, UINT_MAX, 0U)) _exit(2);
        alarm(90);
        char marker = 0;
        _exit(send(3, ".", 1, MSG_NOSIGNAL) == 1 && read(3, &marker, 1) == 1 && marker == '.' ? 0 : 3);
    }
    peer = FD();
    StartupComposefsChild guard;
    if (int err = StartupComposefsChild::adopt(pid, parent.fd(), guard)) return fail("adopt", err);
    if (int err = receiveStartupReadiness(parent.fd(), {pid, uid, gid})) return fail("readiness", err);
    // No overlay is assembled here. Do not use an ordinary install as a lower.
    StartupFilesystem startup(StartupDirectories::unregistered(RunMode::Mode::Root),
        std::move(captured), StartupComposefsGeneration{}, nullptr, &guard);
    if (int err = startup.status()) return fail("startup", err);
    const ProtectedGeneration* held = nullptr;
    if (int err = startup.protectedGeneration(held)) return fail("handoff", err);
    if (!held || held->identifier() != selection.identifier ||
        held->manifestDigest() != selection.manifestDigest || held->entryCount() != entries)
        return fail("selection", -ESTALE);
    size_t visible = 0;
    // Hold the startup files before the graph walk. The native loader and
    // its first guest input are distinct from the later init executable.
    auto pinStaged = [&](const char* path, Object& result) {
        int fd = LegacyProjectionDetail::openPath(lower.descriptor(), path, O_PATH);
        if (fd < 0) return fd;
        FD owned(fd);
        return Object::pin(fd, result);
    };
    Object loader, first, init;
    constexpr auto loaderPath = "usr/libexec/darling/mldr";
    constexpr auto firstPath = "usr/libexec/darling/vchroot";
    constexpr auto initPath = "sbin/launchd";
    if (installed) {
        // Never replace an invalid inherited file with a fresh pathname lookup.
        if (int err = Object::pin(installed->loader.fd(), loader)) return fail("public copy", err);
        if (int err = Object::pin(installed->vchroot.fd(), first)) return fail("public copy", err);
        if (int err = Object::pin(installed->launchd.fd(), init)) return fail("public copy", err);
    } else {
        if (int err = pinStaged(loaderPath, loader)) return fail("public copy", err);
        if (int err = pinStaged(firstPath, first)) return fail("public copy", err);
        if (int err = pinStaged(initPath, init)) return fail("public copy", err);
    }
    if (int err = held->verifyPublicCopy(lower, proof, visible,
            {{loaderPath, loader}, {firstPath, first}, {initPath, init}})) return fail("public copy", err);
    std::printf("Verified %zu public entries against retained generation after drop\n", visible);
    std::vector<uint8_t> header;
    if (int err = held->readRegular("usr/lib/dyld", 0, 8, header)) return fail("dyld", err);
    const uint8_t expected[] = {0xcf, 0xfa, 0xed, 0xfe, 7, 0, 0, 1};
    if (header.size() != sizeof(expected) || std::memcmp(header.data(), expected, sizeof(expected)))
        return fail("x86_64 Mach-O header", -ENOEXEC);
    if (int err = startup.releaseChild(guard)) return fail("protected release", err);
    if (startup.releaseChild(guard) != -ESTALE) return fail("replayed release", -EPROTO);
    int status = 0;
    pid_t reaped;
    do { reaped = waitpid(pid, &status, 0); } while (reaped < 0 && errno == EINTR);
    if (reaped != pid || !WIFEXITED(status) || WEXITSTATUS(status)) return fail("child status", -ECHILD);
    std::puts("Protected CLI generation revalidated and authenticated child released exactly once");
    std::printf("CLI startup retained %u entries and verified dyld after drop to %u/%u\n", entries, uid, gid);
    return 0;
}

int CliStartupCheck::verifyStaged(int argc, char** argv) {
    return verify(argc, argv, nullptr);
}

int CliStartupCheck::verifyInstalled(int argc, char** argv, const InstalledFiles& files) {
    for (int fd : {files.loader.fd(), files.vchroot.fd(), files.launchd.fd()}) {
        if (fd < 3 || fcntl(fd, F_GETFD) != FD_CLOEXEC) return fail("startup descriptor", -EBADF);
    }
    return verify(argc, argv, &files);
}
