// SPDX-License-Identifier: GPL-2.0-or-later
#include "ReceiptTransaction.h"
#include <cstdlib>
#include <cerrno>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unistd.h>

#ifndef RECEIPTS_DIR
#define RECEIPTS_DIR "/private/var/db/receipts"
#endif
using namespace installerinfra;
int main(int argc,char** argv) {
    try {
        const std::string dir=RECEIPTS_DIR;
        const std::string database=dir+"/.darling-install-journal.sqlite3";
        if(argc<2) throw std::invalid_argument("usage: installer-journal status | cancel ID | reconcile ID restore-receipts|finish-receipts|manual-verified NOTE");
        std::string cmd=argv[1];
        if(cmd!="status"&&cmd!="cancel"&&cmd!="reconcile")throw std::invalid_argument("Unknown recovery action");
        if(cmd=="status"&&argc!=2)throw std::invalid_argument("status takes no arguments");
        if(cmd!="status"&&geteuid()!=0)throw std::runtime_error("Recovery requires root");
        if(access(database.c_str(),F_OK)!=0) {
            if(cmd=="status"&&errno==ENOENT){std::cout<<"No journal\n";return 0;}
            throw std::runtime_error("No accessible installation journal");
        }
        JournalLease lease(database);
        InstallJournal journal(database);
        Attempt attempt;
        bool pending=journal.unresolved(attempt);
        if(cmd=="status") {
            if(!pending){std::cout<<"No unresolved installation\n";return 0;}
            ReceiptSnapshot snapshot;
            std::cout<<"Attempt: "<<attempt.id<<"\nPackage: "<<attempt.identifier
                     <<"\nOperation: "<<(attempt.operation==Operation::Install?"install":attempt.operation==Operation::Uninstall?"uninstall":"forget")
                     <<"\nTarget: "<<attempt.target<<"\nVersion: "<<attempt.version
                     <<"\nPhase: "<<phaseName(attempt.phase)
                     <<"\nDetail: "<<attempt.detail
                     <<"\nReceipt snapshot: "<<(journal.loadReceipts(attempt.id,snapshot)?"available":"unavailable")<<"\n";
            return 0;
        }
        if((cmd=="cancel"&&argc!=3)||(cmd=="reconcile"&&argc!=5))
            throw std::invalid_argument("Expected attempt ID and, for reconciliation, action and verification note");
        size_t end=0;
        int64_t id=std::stoll(argv[2],&end);
        if(id<=0||end!=std::string(argv[2]).size()||!pending||id!=attempt.id)
            throw std::runtime_error("Attempt does not match unresolved installation");
        if(cmd=="cancel") {
            if(attempt.phase!=Phase::Prepared)throw std::runtime_error("Only a prepared attempt can be cancelled");
            journal.advance(id,Phase::Prepared,Phase::Failed,"Cancelled before applying");
            std::cout<<"Prepared attempt cancelled\n";return 0;
        }
        std::string action=argv[3],note=argv[4];
        if(note.empty())throw std::invalid_argument("Verification note required");
        if(attempt.phase==Phase::Prepared)throw std::runtime_error("Use cancel for a prepared attempt");
        ReceiptSnapshot snapshot;
        bool hasSnapshot=journal.loadReceipts(id,snapshot);
        if(action=="restore-receipts"||action=="finish-receipts") {
            if(!hasSnapshot)throw std::runtime_error("No receipt snapshot; manually verify/reconcile installed files");
        } else if(action!="manual-verified") throw std::invalid_argument("Unknown reconciliation action");
        if(attempt.phase!=Phase::NeedsReview)
            journal.advance(id,attempt.phase,Phase::NeedsReview,"Operator initiated reconciliation");
        if(action=="restore-receipts")replayReceiptPair(dir,attempt.identifier,snapshot,false);
        if(action=="finish-receipts")replayReceiptPair(dir,attempt.identifier,snapshot,true);
        // The note attests independent verification of payload and script effects;
        // replay alone never proves the package was installed or rolled back.
        journal.advance(id,Phase::NeedsReview,Phase::Reconciled,action+": "+note);
        std::cout<<"Attempt reconciled; native receipts remain authoritative\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<"installer-journal: "<<e.what()<<"\n";return 1;}
}
