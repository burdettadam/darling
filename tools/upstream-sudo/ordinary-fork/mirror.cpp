// Disposable indexed VM only. Exercise Server's actual directory setup as
// the ordinary user before mounting the overlay.
#include <darlingserver/prefix-setup.hpp>
#include <darlingserver/indexed-overlay-preparation.hpp>
#include <darlingserver/startup-directories.hpp>
#include <fcntl.h>
#include <cstring>
#include <unistd.h>
#include <signal.h>
#include <sys/resource.h>
#include <sys/wait.h>

constexpr int flags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC;

// Keep the original reference while checking the configured path after
// each walk. A failed observation must never count as a retryable walk.
static int mirror(const char* path, const char* destination, bool eagerControl = false) {
    using DarlingServer::Filesystem::OverlaySource;
    int lower = open(path, flags);
    if (lower < 0) return 1;
    OverlaySource source;
    if (OverlaySource::observe(lower, source) || !source.readOnly) {
        close(lower);
        return 1;
    }
    int upper = open(destination, flags);
    if (upper < 0) {
        close(lower);
        return 1;
    }
    using namespace DarlingServer::PrefixSetup;
    if (!eagerControl) {
        auto result = prepareIndexedOverlay(source, path, upper);
        int lowerClosed = close(lower);
        int upperClosed = close(upper);
        if (lowerClosed || upperClosed) return 1;
        return result == IndexedPreparation::Complete ? 0 :
            result == IndexedPreparation::Incomplete ? 2 : 1;
    }
    const std::string identity = "indexed-retry\n";
    bool complete = mirrorDirectories(lower, upper, &identity);
    int reopened = open(path, flags);
    bool stable = reopened >= 0 && source.check(reopened) == 0;
    if (reopened >= 0 && close(reopened)) stable = false;
    if (close(lower)) stable = false;
    if (close(upper)) stable = false;
    if (!stable) return 1;
    return complete ? 0 : 2;
}

int main(int argc, char** argv) {
    if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000)
        return 1;
    if (argc == 2 && !std::strcmp(argv[1], "interrupt-refresh")) {
        // Limit only the copier. The next real NonRoot startup must retry.
        pid_t child = fork();
        if (child == 0) {
            int lower = open("/trial/home/update", flags);
            int upper = open("/trial/home/prefix/usr/bin", flags);
            const rlimit limit = {1, 1}, noCore = {0, 0};
            if (lower < 0 || upper < 0 || setrlimit(RLIMIT_CORE, &noCore) ||
                signal(SIGXFSZ, SIG_DFL) == SIG_ERR || setrlimit(RLIMIT_FSIZE, &limit))
                _exit(2);
            DarlingServer::PrefixSetup::copyTree(lower, upper, false);
            _exit(3);
        }
        int status = 0;
        return child > 0 && waitpid(child, &status, 0) == child &&
            WIFSIGNALED(status) && WTERMSIG(status) == SIGXFSZ ? 0 : 1;
    }
    using namespace DarlingServer::PrefixSetup;
    if (argc == 2 && !std::strcmp(argv[1], "resume"))
        return mirror("/mnt/lo/resume", "/mnt/upper/resume");
    if (argc != 1)
        return 1;
    int status = mirror("/mnt/lo/control", "/mnt/upper/control", true);
    if (status) return status;
    return mirror("/mnt/lo/fresh", "/mnt/upper/fresh") == 0 ? 0 : 1;
}
