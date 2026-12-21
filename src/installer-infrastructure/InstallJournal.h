// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef DARLING_INSTALLER_INSTALL_JOURNAL_H
#define DARLING_INSTALLER_INSTALL_JOURNAL_H
#include <cstdint>
#include <string>
#include <vector>
struct sqlite3;

namespace installerinfra {

// The journal records attempts, not installed packages. Native BOMs and plists
// remain authoritative, and scripts/payload changes are not SQLite transactions.
enum class Phase { Prepared=0, Applying=1, Publishing=2, Committed=3,
                   Failed=4, NeedsReview=5, Reconciled=6 };
std::string phaseName(Phase phase);
enum class Operation { Install=0, Uninstall=1, Forget=2 };
struct Attempt {
    int64_t id=0;
    std::string identifier, target, version, detail;
    Phase phase=Phase::Prepared;
    Operation operation=Operation::Install;
};
struct ReceiptImage {
    bool present=false;
    std::vector<uint8_t> bytes;
};
struct ReceiptPair {
    ReceiptImage plist, bom;
};
struct ReceiptSnapshot {
    ReceiptPair before, after;
};
// Single-threaded handle; separate handles/processes coordinate through SQLite.
class InstallJournal {
public:
    explicit InstallJournal(const std::string& database);
    ~InstallJournal();
    InstallJournal(const InstallJournal&)=delete;
    InstallJournal& operator=(const InstallJournal&)=delete;

    // One unresolved attempt across a receipt domain; do not clear it on open.
    int64_t begin(const std::string& identifier, const std::string& target,
                  const std::string& version, Operation operation=Operation::Install);
    // Compare-and-set transition. Never convert an ambiguous attempt to committed.
    void advance(int64_t id, Phase expected, Phase next, const std::string& detail="");
    bool unresolved(Attempt& result) const;
    void requireResolved() const;
    void stageReceipts(int64_t id,const ReceiptSnapshot& snapshot);
    bool loadReceipts(int64_t id,ReceiptSnapshot& snapshot) const;
private:
    sqlite3* db=nullptr;
};
}
#endif

