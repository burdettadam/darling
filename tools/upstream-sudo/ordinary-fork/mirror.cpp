// Disposable indexed VM only. Exercise Server's actual directory setup as
// the ordinary user, before mounting the overlay. Never copy payload files.
#include <darlingserver/prefix-setup.hpp>
#include <fcntl.h>
#include <unistd.h>

int main() {
    if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000)
        return 1;
    constexpr int flags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC;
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
