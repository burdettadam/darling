#include "PayloadHardlinks.h"
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <unistd.h>
#include <sys/stat.h>
#include <string>
#include <cstdio>

static void check(bool b) { if (!b) throw std::runtime_error("assertion failed"); }
template<class F> static void rejects(F fn) {
    try { fn(); } catch (const std::runtime_error&) { return; }
    throw std::logic_error("incorrectly accepted unsafe link");
}
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    std::string root(argv[1]);
    auto path = [&](const char* s) { return root + "/" + s; };
    try {
        check(mkdir(path("sub").c_str(), 0700) == 0);
        std::ofstream(path("first")) << "hello";
        std::ofstream(path("sub/second")) << "old";
        PayloadHardlinks links(root);
        links.remember("./first");
        links.create("sub/second", "first");
        struct stat a{}, b{};
        check(stat(path("first").c_str(), &a) == 0);
        check(stat(path("sub/second").c_str(), &b) == 0);
        check(a.st_ino == b.st_ino && a.st_dev == b.st_dev && a.st_nlink == 2);
        std::ifstream input(path("sub/second"));
        std::string bytes; input >> bytes; check(bytes == "hello");
        links.create("nested/deep/third", "first");
        check(stat(path("nested/deep/third").c_str(), &b) == 0 && b.st_ino == a.st_ino);
        rejects([&]{ links.create("other", "unknown"); });
        rejects([&]{ links.create("./first", "first"); });
        rejects([&]{ links.create("../bad", "first"); });
        rejects([&]{ links.create("/bad", "first"); });
        check(symlink("sub", path("alias").c_str()) == 0);
        rejects([&]{ links.create("alias/bad", "first"); });
        rejects([&]{ links.remember("alias/second"); });
        check(symlink("first", path("symlink").c_str()) == 0);
        rejects([&]{ links.remember("symlink"); });
        links.create("symlink", "first");
        check(lstat(path("symlink").c_str(), &b) == 0 && S_ISREG(b.st_mode) && b.st_ino == a.st_ino);
        check(rename(path("first").c_str(), path("original").c_str()) == 0);
        std::ofstream(path("first")) << "replacement";
        rejects([&]{ links.create("bad", "first"); });
        check(access(path("bad").c_str(), F_OK) != 0);
        std::cout << "PASS: physical hardlink inode/content, overwrite, path and stale-source checks\n";
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
