#ifndef PAYLOADHARDLINKS_H
#define PAYLOADHARDLINKS_H

#include <map>
#include <string>
#include <sys/stat.h>

// Installer-only filesystem policy: never follow archive-controlled directory
// symlinks when resolving hardlink endpoints. The selected destination itself
// is the install root and may resolve through a user-selected mount/symlink.
class PayloadHardlinks {
public:
    explicit PayloadHardlinks(std::string destination);
    ~PayloadHardlinks();
    PayloadHardlinks(const PayloadHardlinks&) = delete;
    PayloadHardlinks& operator=(const PayloadHardlinks&) = delete;
    void remember(const std::string& path);
    void create(const std::string& path, const std::string& target);
private:
    std::string destination_;
    int root_ = -1;
    std::map<std::string, struct stat> installed_;
    int root();
};
#endif
