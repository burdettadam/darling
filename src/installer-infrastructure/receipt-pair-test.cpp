// SPDX-License-Identifier: GPL-2.0-or-later
#include "JournalAttempt.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
using namespace installerinfra;
ReceiptImage image(const std::string& s){ReceiptImage v;v.present=true;v.bytes.assign(s.begin(),s.end());return v;}
bool equal(const ReceiptImage& a,const ReceiptImage& b){return a.present==b.present&&a.bytes==b.bytes;}
int main(int argc,char** argv) {
    assert(argc==2);
    std::string dir=argv[1],db=dir+"/.darling-install-journal.sqlite3",id="org.darling.fixture";
    ReceiptPair before,after;before.plist=image("old plist");before.bom=image("old BOM");
    after.plist=image("new plist");after.bom=image("new BOM");
    publishReceiptPair(dir,id,before);
    // First acquire a lease and prove a second recovery/installer lease fails.
    {JournalLease hold(db);bool blocked=false;try{JournalLease other(db);}catch(const std::exception&){blocked=true;}assert(blocked);}
    // Simulate a crash exactly after the first native file was published.
    pid_t kid=fork();assert(kid>=0);
    if(!kid) {
        JournalLease hold(db);InstallJournal journal(db);auto n=journal.begin(id,"/","2");
        journal.advance(n,Phase::Prepared,Phase::Applying);
        journal.advance(n,Phase::Applying,Phase::Publishing);
        ReceiptSnapshot s;s.before=readReceiptPair(dir,id);s.after=after;journal.stageReceipts(n,s);
        std::ofstream bom(dir+"/"+id+".bom",std::ios::binary|std::ios::trunc);bom<<"new BOM";bom.close();
        _exit(0);
    }
    int status=0;assert(waitpid(kid,&status,0)==kid&&WIFEXITED(status)&&WEXITSTATUS(status)==0);
    {JournalLease hold(db);InstallJournal journal(db);Attempt a;ReceiptSnapshot s;
        assert(journal.unresolved(a)&&a.phase==Phase::Publishing&&journal.loadReceipts(a.id,s));
        assert(equal(readReceiptPair(dir,id).bom,after.bom)&&equal(readReceiptPair(dir,id).plist,before.plist));
        journal.advance(a.id,Phase::Publishing,Phase::NeedsReview,"fixture");
        replayReceiptPair(dir,id,s,true);
        assert(equal(readReceiptPair(dir,id).bom,after.bom)&&equal(readReceiptPair(dir,id).plist,after.plist));
        replayReceiptPair(dir,id,s,false);replayReceiptPair(dir,id,s,false);
        ReceiptPair external=before;external.plist=image("unrelated");
        publishReceiptPair(dir,id,external);
        bool blocked=false;try{replayReceiptPair(dir,id,s,true);}catch(const std::exception&){blocked=true;}
        assert(blocked&&equal(readReceiptPair(dir,id).plist,external.plist));
        publishReceiptPair(dir,id,before);
        assert(equal(readReceiptPair(dir,id).bom,before.bom)&&equal(readReceiptPair(dir,id).plist,before.plist));
        journal.advance(a.id,Phase::NeedsReview,Phase::Reconciled,"fixture verified");
        assert(!journal.loadReceipts(a.id,s));
    }
    // Missing BOM on a successful upgrade removes the old BOM.
    after.bom=ReceiptImage{};
    {JournalAttempt attempt(db,id,"/","3");attempt.applying();attempt.publishing();attempt.publish(dir,id,after);attempt.committed();}
    auto actual=readReceiptPair(dir,id);assert(equal(actual.plist,after.plist)&&!actual.bom.present);
    {
        JournalLease hold(db);
        InstallJournal(db).requireResolved();
        publishReceiptPair(dir,id,before);
        publishReceiptPair(dir,id,ReceiptPair{});
        auto removed=readReceiptPair(dir,id);
        assert(!removed.plist.present && !removed.bom.present);
    }
    std::cout<<"Receipt pair replay, lease exclusion and BOM absence passed\n";
}
