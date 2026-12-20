// Linux host only. Force the actual member staging writes to fail with ENOSPC.
#include "FileReader.h"
#include "XARArchive.h"
#include <cerrno>
#include <cstdio>
#include <dirent.h>
#include <stdexcept>

static bool full;
extern "C" FILE* __real_tmpfile();
extern "C" FILE* __wrap_tmpfile()
{
    return full ? std::fopen("/dev/full", "wb") : __real_tmpfile();
}

static unsigned descriptors()
{
    DIR* d = opendir("/proc/self/fd");
    if (!d)
        throw std::runtime_error("Cannot count descriptors");
    unsigned n = 0;
    while (readdir(d))
        ++n;
    closedir(d);
    return n;
}

int main(int argc, char** argv)
{
    if (argc != 2)
        return 2;
    XARArchive dir(std::make_shared<FileReader>(argv[1]));
    unsigned before = descriptors();
    for (auto name : {"PackageInfo", "Payload"}) {
        full = true;
        try {
            std::unique_ptr<Reader> member(dir.openFile(name));
            return 1;
        } catch (const std::runtime_error&) {
            if (errno != ENOSPC || descriptors() != before)
                return 1;
        }
        full = false;
        {
            std::unique_ptr<Reader> member(dir.openFile(name));
            if (!member || !member->length())
                return 1;
        }
        if (descriptors() != before)
            return 1;
    }
    std::puts("PASS: staging rejects full storage, releases descriptors and recovers");
}
