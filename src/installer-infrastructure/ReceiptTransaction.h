// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef DARLING_INSTALLER_RECEIPT_TRANSACTION_H
#define DARLING_INSTALLER_RECEIPT_TRANSACTION_H
#include "InstallJournal.h"
namespace installerinfra {
// Cooperative lease shared by the journal-aware installer and recovery tool.
// The lock file is never removed while this protocol is in use.
class JournalLease {
public:
    explicit JournalLease(const std::string& database);
    ~JournalLease();
    JournalLease(const JournalLease&)=delete;
    JournalLease& operator=(const JournalLease&)=delete;
private:
    int fd=-1;
};
ReceiptPair readReceiptPair(const std::string& directory,const std::string& identifier);
void publishReceiptPair(const std::string& directory,const std::string& identifier,
                        const ReceiptPair& pair);
void replayReceiptPair(const std::string& directory,const std::string& identifier,
                       const ReceiptSnapshot& snapshot,bool finish);
std::string phaseName(Phase phase);
}
#endif
