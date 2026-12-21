#include "PayloadHardlinks.h"
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
#include <cstring>
#include <stdexcept>
#include <utility>
#include <vector>

namespace {
struct Fd {
    int value;
    explicit Fd(int fd) : value(fd) {}
    ~Fd() { if (value >= 0) close(value); }
    Fd(const Fd&) = delete;
    Fd& operator=(const Fd&) = delete;
    void reset(int fd) { if (value >= 0) close(value); value = fd; }
};
[[noreturn]] void fail(const char* msg) {
    throw std::runtime_error(std::string(msg) + ": " + std::strerror(errno));
}
std::vector<std::string> components(const std::string& path) {
    if (path.empty() || path[0] == '/' || path.find('\0') != std::string::npos)
        throw std::runtime_error("Invalid hardlink path");
    std::vector<std::string> result;
    size_t begin = 0;
    while (begin < path.size()) {
        auto end = path.find('/', begin);
        auto item = path.substr(begin, end == std::string::npos ? end : end - begin);
        if (item == "..") throw std::runtime_error("Invalid hardlink parent");
        if (!item.empty() && item != ".") result.push_back(item);
        if (end == std::string::npos) break;
        begin = end + 1;
    }
    if (result.empty()) throw std::runtime_error("Empty hardlink path");
    return result;
}
std::string key(const std::vector<std::string>& parts) {
    std::string result;
    for (const auto& p : parts) { if (!result.empty()) result += '/'; result += p; }
    return result;
}
void parent(int root, const std::vector<std::string>& parts, Fd& fd, bool create = false) {
    fd.reset(dup(root));
    if (fd.value < 0) fail("Cannot duplicate hardlink root");
    for (size_t i = 0; i + 1 < parts.size(); ++i) {
        int next = openat(fd.value, parts[i].c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        if (next < 0 && errno == ENOENT && create) {
            if (mkdirat(fd.value, parts[i].c_str(), 0755) != 0 && errno != EEXIST)
                fail("Cannot create hardlink parent");
            next = openat(fd.value, parts[i].c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        }
        if (next < 0) fail("Cannot resolve hardlink directory");
        fd.reset(next);
    }
}
struct stat regular(int fd, const std::string& name) {
    struct stat st{};
    if (fstatat(fd, name.c_str(), &st, AT_SYMLINK_NOFOLLOW) != 0)
        fail("Cannot inspect hardlink endpoint");
    if (!S_ISREG(st.st_mode)) throw std::runtime_error("Hardlink endpoint is not a regular file");
    return st;
}
bool same(const struct stat& a, const struct stat& b) {
    return a.st_dev == b.st_dev && a.st_ino == b.st_ino;
}
}
PayloadHardlinks::PayloadHardlinks(std::string destination)
    : destination_(std::move(destination)) {}
PayloadHardlinks::~PayloadHardlinks() { if (root_ >= 0) close(root_); }
int PayloadHardlinks::root() {
    if (root_ < 0)
        root_ = open(destination_.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (root_ < 0) fail("Cannot open hardlink destination");
    return root_;
}
void PayloadHardlinks::remember(const std::string& path) {
    auto parts = components(path);
    Fd fd(-1);
    parent(root(), parts, fd);
    auto st = regular(fd.value, parts.back());
    if (!installed_.emplace(key(parts), st).second)
        throw std::runtime_error("Duplicate hardlink source");
}
void PayloadHardlinks::create(const std::string& path, const std::string& target) {
    auto dest = components(path);
    auto source = components(target);
    if (key(dest) == key(source)) throw std::runtime_error("Hardlink paths alias");
    auto expected = installed_.find(key(source));
    if (expected == installed_.end()) throw std::runtime_error("Hardlink source was not installed");
    Fd from(-1), to(-1);
    parent(root(), source, from);
    parent(root(), dest, to, true);
    if (!same(regular(from.value, source.back()), expected->second))
        throw std::runtime_error("Hardlink source changed after installation");
    // Match normal installer overwrite semantics without following a symlink.
    if (unlinkat(to.value, dest.back().c_str(), 0) != 0 && errno != ENOENT)
        fail("Cannot replace hardlink destination");
    if (linkat(from.value, source.back().c_str(), to.value, dest.back().c_str(), 0) != 0)
        fail("Cannot materialize hardlink");
    // Detect source replacement between stat and link. A later installation
    // transaction policy still owns protection against hostile concurrent writers.
    struct stat linked{};
    if (fstatat(to.value, dest.back().c_str(), &linked, AT_SYMLINK_NOFOLLOW) != 0 ||
        !S_ISREG(linked.st_mode) || !same(linked, expected->second)) {
        unlinkat(to.value, dest.back().c_str(), 0);
        throw std::runtime_error("Hardlink source changed during creation");
    }
}
