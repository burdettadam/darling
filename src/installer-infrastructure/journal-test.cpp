// SPDX-License-Identifier: GPL-2.0-or-later
#include "InstallJournal.h"
#include "JournalAttempt.h"
#include <sqlite3.h>
#include <cassert>
#include <iostream>
#include <stdexcept>
#include <sys/wait.h>
#include <unistd.h>
using namespace installerinfra;

template<class F> void rejects(F f) {
    bool caught=false;
    try { f(); } catch(const std::exception&) { caught=true; }
    assert(caught);
}
int main(int argc,char** argv) {
    assert(argc==2);
    std::string db=argv[1];
    // Migrate an existing v2 journal with history, not a fresh database.
    sqlite3* old=nullptr;
    assert(sqlite3_open(db.c_str(),&old)==SQLITE_OK);
    assert(sqlite3_exec(old,"CREATE TABLE install_attempt(id INTEGER PRIMARY KEY,identifier TEXT NOT NULL,target TEXT NOT NULL,version TEXT NOT NULL,phase INTEGER NOT NULL,detail TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP); INSERT INTO install_attempt(identifier,target,version,phase) VALUES('legacy','/','1',0); PRAGMA user_version=2;",nullptr,nullptr,nullptr)==SQLITE_OK);
    sqlite3_close(old);
    {InstallJournal journal(db);Attempt a;
        assert(journal.unresolved(a)&&a.identifier=="legacy"&&a.operation==Operation::Install);
        journal.advance(a.id,Phase::Prepared,Phase::Failed,"legacy cancelled");
    }
    int64_t first;
    {
        InstallJournal journal(db);
        first=journal.begin("org.darling.test", "/", "1");
        Attempt a;
        assert(journal.unresolved(a) && a.id==first && a.phase==Phase::Prepared);
        InstallJournal other(db);
        rejects([&]{other.begin("second","/","1");});
        rejects([&]{journal.advance(first,Phase::Prepared,Phase::Committed);});
        journal.advance(first,Phase::Prepared,Phase::Applying);
        rejects([&]{journal.advance(first,Phase::Prepared,Phase::Failed,"wrong state");});
        rejects([&]{journal.advance(first,Phase::Applying,Phase::Failed,"payload touched");});
        journal.advance(first,Phase::Applying,Phase::Publishing);
        journal.advance(first,Phase::Publishing,Phase::Committed);
        assert(!other.unresolved(a));
    }
    // Independent process exits while an attempt is applying, without cleanup.
    pid_t kid=fork();
    assert(kid>=0);
    if(!kid) {
        try {
            InstallJournal journal(db);
            auto id=journal.begin("org.darling.interrupted","/","2");
            journal.advance(id,Phase::Prepared,Phase::Applying);
            _exit(0);
        } catch (...) { _exit(1); }
    }
    int status=0;
    assert(waitpid(kid,&status,0)==kid && WIFEXITED(status) && WEXITSTATUS(status)==0);
    {
        InstallJournal journal(db);
        Attempt a;
        assert(journal.unresolved(a) && a.phase==Phase::Applying &&
            a.identifier=="org.darling.interrupted" && a.id!=first);
        rejects([&]{journal.begin("blocked","/","1");});
        journal.advance(a.id,Phase::Applying,Phase::NeedsReview,"interrupted");
        rejects([&]{journal.advance(a.id,Phase::NeedsReview,Phase::Committed);});
        rejects([&]{journal.begin("blocked","/","1");});
        journal.advance(a.id,Phase::NeedsReview,Phase::Reconciled,"operator verified");
        assert(!journal.unresolved(a));
        auto id=journal.begin("org.darling.next","/","3");
        rejects([&]{journal.advance(id,Phase::Prepared,Phase::Failed);});
        journal.advance(id,Phase::Prepared,Phase::Failed,"no changes");
    }
    {
        InstallJournal journal(db);
        Attempt a;
        assert(!journal.unresolved(a));
    }
    // Destructor records an unresolved mutation failure rather than success.
    {
        JournalAttempt attempt(db,"exception","/","1");
        attempt.applying();
    }
    {
        InstallJournal journal(db);
        Attempt a;
        assert(journal.unresolved(a) && a.phase==Phase::NeedsReview);
        rejects([&]{journal.requireResolved();});
        const auto original=a.id;
        try {
            journal.begin("exception", "/", "2");
            assert(false && "retry must wait for review");
        } catch (const std::runtime_error& e) {
            assert(std::string(e.what())=="Unresolved installation attempt "+
                std::to_string(original)+" (needs-review). Run installer-journal status");
        }
        assert(journal.unresolved(a) && a.id==original && a.phase==Phase::NeedsReview);
        journal.advance(a.id,Phase::NeedsReview,Phase::Reconciled,"checked");
        journal.requireResolved();
    }
    {
        JournalAttempt attempt(db,"preflight","/","1");
    }
    {
        InstallJournal journal(db);
        Attempt a;
        assert(!journal.unresolved(a));
    }
    std::cout<<"SQLite "<<sqlite3_libversion()<<": ";
    std::cout<<"Journal transition, writer exclusion and interrupted attempt tests passed\n";
}

