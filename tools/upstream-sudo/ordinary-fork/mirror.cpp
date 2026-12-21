// Disposable indexed VM only. Exercise Server's actual directory setup as
// the ordinary user before mounting the overlay.
#include <darlingserver/prefix-setup.hpp>
#include <fcntl.h>
#include <cstring>
#include <unistd.h>
#include <signal.h>
#include <sys/resource.h>
#include <sys/wait.h>

int main(int argc, char** argv) {
    if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000)
        return 1;
    constexpr int flags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC;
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
    if (argc == 2 && !std::strcmp(argv[1], "resume")) {
        int lower = open("/mnt/lo/resume", flags);
        int upper = open("/mnt/upper/resume", flags);
        if (lower < 0 || upper < 0)
            return 1;
        bool complete = DarlingServer::PrefixSetup::resumeOverlayDirectories(lower, upper);
        int lowerStatus = close(lower);
        int upperStatus = close(upper);
        if (lowerStatus || upperStatus)
            return 1;
        return complete ? 0 : 2;
    }
    if (argc != 1)
        return 1;
    int lower = open("/mnt/lo/control", flags);
    int upper = open("/mnt/upper/control", flags);
    if (lower < 0 || upper < 0)
        return 1;
    const std::string identity = "indexed-retry\n";
    bool complete = DarlingServer::PrefixSetup::mirrorDirectories(lower, upper, &identity);
    int lowerStatus = close(lower);
    int upperStatus = close(upper);
    if (lowerStatus != 0 || upperStatus != 0)
        return 1;
    if (!complete)
        return 2;
    lower = open("/mnt/lo/fresh", flags);
    upper = open("/mnt/upper/fresh", flags);
    if (lower < 0 || upper < 0)
        return 1;
    complete = DarlingServer::PrefixSetup::mirrorFreshOverlayDirectories(lower, upper);
    lowerStatus = close(lower);
    upperStatus = close(upper);
    return complete && lowerStatus == 0 && upperStatus == 0 ? 0 : 1;
}
