// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef DARLING_INSTALLER_JOURNAL_ATTEMPT_H
#define DARLING_INSTALLER_JOURNAL_ATTEMPT_H
#include "ReceiptTransaction.h"

namespace installerinfra {
// Integrator holds one instance for the component install. A destructor cannot
// roll back scripts or filesystem changes; it only records an unresolved state.
class JournalAttempt {
public:
    JournalAttempt(const std::string& database,const std::string& id,
                   const std::string& target,const std::string& version)
        : lease(database), journal(database), attempt(journal.begin(id,target,version)) {}
    ~JournalAttempt() noexcept {
        try {
            if (phase==Phase::Prepared)
                journal.advance(attempt,phase,Phase::Failed,"Stopped before applying");
            else if (phase==Phase::Applying || phase==Phase::Publishing)
                journal.advance(attempt,phase,Phase::NeedsReview,"Installation stopped after applying began");
        } catch (...) {
            // A committed phase remains durable, or an unresolved attempt will
            // prevent silently starting a second install. Never mask original error.
        }
    }
    void applying(){advance(Phase::Applying);}
    void publishing(){advance(Phase::Publishing);}
    void publish(const std::string& directory,const std::string& identifier,const ReceiptPair& after) {
        ReceiptSnapshot snapshot;
        snapshot.before=readReceiptPair(directory,identifier);snapshot.after=after;
        journal.stageReceipts(attempt,snapshot);
        publishReceiptPair(directory,identifier,after);
    }
    void committed(){advance(Phase::Committed);}
private:
    void advance(Phase next) {
        journal.advance(attempt,phase,next);
        phase=next;
    }
    JournalLease lease;
    InstallJournal journal;
    int64_t attempt;
    Phase phase=Phase::Prepared;
};
}
#endif

