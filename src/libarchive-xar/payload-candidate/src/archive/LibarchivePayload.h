#ifndef LIBARCHIVEPAYLOAD_H
#define LIBARCHIVEPAYLOAD_H
#include "SequentialAccessDirectory.h"

// Experimental payload decoder. Installation policy remains with Installer.
class LibarchivePayload : public SequentialAccessDirectory {
public:
    explicit LibarchivePayload(std::shared_ptr<Reader> source);
    ~LibarchivePayload() override;
    bool next(std::string& name, struct stat& st, std::shared_ptr<Reader>& reader) override;
private:
    struct State;
    std::unique_ptr<State> state;
};
#endif
