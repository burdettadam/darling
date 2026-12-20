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
    bool complete = DarlingServer::PrefixSetup::mirrorDirectories(lower, upper);
    int lowerStatus = close(lower);
    int upperStatus = close(upper);
    return !complete || lowerStatus != 0 || upperStatus != 0;
}
