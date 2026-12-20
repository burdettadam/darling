#ifndef LIBARCHIVEPAYLOAD_H
#define LIBARCHIVEPAYLOAD_H
#include "SequentialAccessDirectory.h"

// Experimental payload decoder. Installation policy remains with Installer.
class LibarchivePayload : public SequentialAccessDirectory {
public:
    explicit LibarchivePayload(std::shared_ptr<Reader> source);
    ~LibarchivePayload() override;
    bool next(std::string& name, struct stat& st, std::shared_ptr<Reader>& reader) override;
    // Empty for an ordinary entry or the first path in a hardlink group.
    const std::string& hardlinkTarget() const;
private:
    struct State;
    std::unique_ptr<State> state;
};
#endif
