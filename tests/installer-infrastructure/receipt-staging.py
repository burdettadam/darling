#!/usr/bin/env python3
"""Linux-only smoke test of the pinned installer's POSIX receipt helper."""
import pathlib
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parents[2]
source = (root / "src/external/installer/src/pkg/ReceiptsDb.cpp").read_text()
# Isolate the POSIX implementation from the CoreFoundation-dependent code.
# Full receipt serialization and guest filesystem semantics require guest tests.
helper = source[source.index("static void mkdirs(const char* dir)\n{"):
                source.index("void ReceiptsDb::putInstalledPackageInfo")]
program = r'''
#include <unistd.h>
#include <memory>
#include <cstring>
#include <cerrno>
#include <cstdlib>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <fstream>
#include <iterator>
#include <cassert>
#include <dirent.h>
using UInt8 = unsigned char;
''' + helper + r'''
int main(int argc, char** argv)
{
    assert(argc == 2);
    std::string dir = std::string(argv[1]) + "/receipts/nested";
    mkdirs(dir.c_str());
    std::string path = dir + "/test.plist";
    std::string data(140000, 'x');
    replaceReceipt(path, (const UInt8*)data.data(), data.size());
    std::ifstream original(path);
    auto read = [](std::ifstream& f) {
        return std::string(std::istreambuf_iterator<char>(f), {});
    };
    std::string replacement = "new receipt";
    replaceReceipt(path, (const UInt8*)replacement.data(), replacement.size());
    assert(read(original) == data); // existing readers retain the old inode
    std::ifstream fresh(path);
    assert(read(fresh) == replacement);
    struct stat st;
    assert(stat(path.c_str(), &st) == 0 && (st.st_mode & 0777) == 0644);

    bool failed = false;
    try { replaceReceipt(dir, (const UInt8*)data.data(), data.size()); }
    catch (const std::exception&) { failed = true; }
    assert(failed);
    DIR* d = opendir((std::string(argv[1]) + "/receipts").c_str());
    assert(d);
    int count = 0;
    while (readdir(d)) ++count;
    closedir(d);
    assert(count == 3); // no leftover staged file

    failed = false;
    try { mkdirs((path + "/child").c_str()); }
    catch (const std::exception&) { failed = true; }
    assert(failed);
}
'''
with tempfile.TemporaryDirectory() as work:
    work = pathlib.Path(work)
    (work / "test.cpp").write_text(program)
    subprocess.run(["c++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                    str(work / "test.cpp"), "-o", str(work / "test")], check=True)
    subprocess.run([str(work / "test"), str(work)], check=True)
print("Native receipt staging smoke test passed")
