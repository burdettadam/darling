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
        ReceiptSnapshot s;s.before=readReceiptPair(dir,id);s.after=after;journal.stageReceipts(n,s);
        journal.advance(n,Phase::Prepared,Phase::Applying);
        journal.advance(n,Phase::Applying,Phase::Publishing);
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
    {JournalAttempt attempt(db,id,"/","3");attempt.stage(dir,id,after);attempt.applying();attempt.publishing();attempt.publish(dir,id);attempt.committed();}
    auto actual=readReceiptPair(dir,id);assert(equal(actual.plist,after.plist)&&!actual.bom.present);
    {
        JournalLease hold(db);
        InstallJournal(db).requireResolved();
        publishReceiptPair(dir,id,before);
        publishReceiptPair(dir,id,ReceiptPair{});
        auto removed=readReceiptPair(dir,id);
        assert(!removed.plist.present && !removed.bom.present);
    }
    // Receipt removal survives interruption after the first unlink.
    publishReceiptPair(dir,id,before);
    kid=fork();assert(kid>=0);
    if(!kid) {
        JournalAttempt removal(db,id,"/","",Operation::Uninstall);
        removal.stage(dir,id,ReceiptPair{},true);removal.applying();
        removal.publishing();
        assert(unlink((dir+"/"+id+".bom").c_str())==0);
        _exit(0);
    }
    assert(waitpid(kid,&status,0)==kid&&WIFEXITED(status)&&WEXITSTATUS(status)==0);
    {JournalLease hold(db);InstallJournal journal(db);Attempt a;ReceiptSnapshot snap;
        assert(journal.unresolved(a)&&a.operation==Operation::Uninstall&&journal.loadReceipts(a.id,snap));
        assert(readReceiptPair(dir,id).plist.present&&!readReceiptPair(dir,id).bom.present);
        journal.advance(a.id,Phase::Publishing,Phase::NeedsReview,"fixture");
        replayReceiptPair(dir,id,snap,false);
        assert(equal(readReceiptPair(dir,id).bom,before.bom));
        replayReceiptPair(dir,id,snap,true);
        assert(!readReceiptPair(dir,id).plist.present&&!readReceiptPair(dir,id).bom.present);
        journal.advance(a.id,Phase::NeedsReview,Phase::Reconciled,"fixture verified");
    }
    publishReceiptPair(dir,id,before);
    {JournalAttempt forget(db,id,"/","",Operation::Forget);forget.stage(dir,id,ReceiptPair{},true);
        forget.applying();forget.publishing();forget.publish(dir,id);forget.committed();}
    assert(!readReceiptPair(dir,id).plist.present&&!readReceiptPair(dir,id).bom.present);
    // Over-limit old receipts fail during preflight, before any mutation.
    std::string huge=dir+"/"+id+".bom";
    {std::ofstream f(huge);f<<'x';}
    assert(truncate(huge.c_str(),64*1024*1024+1)==0);
    bool refused=false;
    try {
        JournalAttempt forget(db,id,"/","",Operation::Forget);
        forget.stage(dir,id,ReceiptPair{},true);
    } catch(const std::exception&) {refused=true;}
    assert(refused&&access(huge.c_str(),F_OK)==0);assert(unlink(huge.c_str())==0);
    {InstallJournal j(db);Attempt a;assert(!j.unresolved(a));}
    std::cout<<"Receipt pair replay, lease exclusion, BOM absence, removal and preflight bounds passed\n";
}
