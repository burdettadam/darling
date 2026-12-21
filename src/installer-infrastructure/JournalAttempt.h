// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef DARLING_INSTALLER_JOURNAL_ATTEMPT_H
#define DARLING_INSTALLER_JOURNAL_ATTEMPT_H
#include "ReceiptTransaction.h"
#include <stdexcept>

namespace installerinfra {
// Integrator holds one instance for the component install. A destructor cannot
// roll back scripts or filesystem changes; it only records an unresolved state.
class JournalAttempt {
public:
    JournalAttempt(const std::string& database,const std::string& id,
                   const std::string& target,const std::string& version, Operation operation=Operation::Install)
        : lease(database), journal(database), attempt(journal.begin(id,target,version,operation)) {}
    ~JournalAttempt() noexcept {
        try {
            if (phase==Phase::Prepared)
                journal.advance(attempt,phase,Phase::Failed,"Stopped before applying");
            else if (phase==Phase::Applying || phase==Phase::Publishing)
                journal.advance(attempt,phase,Phase::NeedsReview,"Package operation stopped after applying began");
        } catch (...) {
            // A committed phase remains durable, or an unresolved attempt will
            // prevent silently starting a second install. Never mask original error.
        }
    }
    // Persist the before/after native pair before irreversible payload actions.
    // The lease covers all cooperating package operations and recovery.
    void stage(const std::string& directory,const std::string& identifier,
               const ReceiptPair& after,bool requireExisting=false) {
        ReceiptSnapshot snapshot;
        snapshot.before=readReceiptPair(directory,identifier);
        if(requireExisting && !snapshot.before.plist.present && !snapshot.before.bom.present)
            throw std::runtime_error("No such package is installed");
        snapshot.after=after;
        journal.stageReceipts(attempt,snapshot);
    }
    void applying(){advance(Phase::Applying);}
    void publishing(){advance(Phase::Publishing);}
    void publish(const std::string& directory,const std::string& identifier) {
        if(phase!=Phase::Publishing) throw std::runtime_error("Receipt publication is not ready");
        ReceiptSnapshot snapshot;
        if(!journal.loadReceipts(attempt,snapshot))
            throw std::runtime_error("Missing staged receipt pair");
        replayReceiptPair(directory,identifier,snapshot,true);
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

