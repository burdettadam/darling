// SPDX-License-Identifier: GPL-2.0-or-later
#include "InstallJournal.h"
#include <sqlite3.h>
#include <stdexcept>
#include <utility>

namespace installerinfra {
namespace {
void fail(sqlite3* db,const char* operation) {
    throw std::runtime_error(std::string(operation)+": "+sqlite3_errmsg(db));
}
void execute(sqlite3* db,const char* sql) {
    if (sqlite3_exec(db,sql,nullptr,nullptr,nullptr)!=SQLITE_OK) fail(db,"Journal SQL");
}
struct Statement {
    sqlite3* db;
    sqlite3_stmt* stmt=nullptr;
    Statement(sqlite3* db,const char* sql):db(db) {
        if (sqlite3_prepare_v2(db,sql,-1,&stmt,nullptr)!=SQLITE_OK) fail(db,"Prepare journal");
    }
    ~Statement(){sqlite3_finalize(stmt);}
    void text(int index,const std::string& value) {
        if (value.size()>0x7fffffff || sqlite3_bind_text(stmt,index,value.data(),
                static_cast<int>(value.size()),SQLITE_TRANSIENT)!=SQLITE_OK)
            fail(db,"Bind journal text");
    }
    void integer(int index,int64_t value){
        if (sqlite3_bind_int64(stmt,index,value)!=SQLITE_OK) fail(db,"Bind journal integer");
    }
    int step(){
        int result=sqlite3_step(stmt);
        if (result!=SQLITE_ROW && result!=SQLITE_DONE) fail(db,"Step journal");
        return result;
    }
    std::string getText(int i){
        auto ptr=sqlite3_column_text(stmt,i);
        if (!ptr) return {};
        return std::string(reinterpret_cast<const char*>(ptr),sqlite3_column_bytes(stmt,i));
    }
};
bool permitted(Phase old,Phase next) {
    switch(old) {
        case Phase::Prepared: return next==Phase::Applying || next==Phase::Failed;
        case Phase::Applying: return next==Phase::Publishing || next==Phase::NeedsReview;
        case Phase::Publishing: return next==Phase::Committed || next==Phase::NeedsReview;
        case Phase::NeedsReview: return next==Phase::Reconciled;
        default: return false;
    }
}
}

InstallJournal::InstallJournal(const std::string& database) {
    if (database.empty() || database==":memory:" || database.find('\0')!=std::string::npos)
        throw std::invalid_argument("Journal requires a persistent database path");
    int status=sqlite3_open_v2(database.c_str(),&db,
            SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE,nullptr);
    try {
        if (status!=SQLITE_OK) {
            if (!db) throw std::runtime_error("Cannot open journal");
            fail(db,"Open journal");
        }
        if (sqlite3_busy_timeout(db,5000)!=SQLITE_OK) fail(db,"Set journal timeout");
        execute(db,"PRAGMA synchronous=FULL");
        execute(db,"BEGIN IMMEDIATE");
        {
            Statement version(db,"PRAGMA user_version");
            if (version.step()!=SQLITE_ROW) fail(db,"Read journal schema version");
            int v=sqlite3_column_int(version.stmt,0);
            if (v!=0 && v!=1) throw std::runtime_error("Unsupported journal schema version");
        }
        execute(db,
            "CREATE TABLE IF NOT EXISTS install_attempt("
            "id INTEGER PRIMARY KEY, identifier TEXT NOT NULL, target TEXT NOT NULL,"
            "version TEXT NOT NULL, phase INTEGER NOT NULL CHECK(phase BETWEEN 0 AND 6),"
            "detail TEXT NOT NULL DEFAULT '',"
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,"
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);"
            // A partial unique index makes admission atomic across processes.
            "CREATE UNIQUE INDEX IF NOT EXISTS one_unresolved_install "
            "ON install_attempt((1)) WHERE phase IN (0,1,2,5);"
            "PRAGMA user_version=1;");
        execute(db,"COMMIT");
    } catch (...) {
        if (db) { sqlite3_exec(db,"ROLLBACK",nullptr,nullptr,nullptr); sqlite3_close(db); db=nullptr; }
        throw;
    }
}
InstallJournal::~InstallJournal(){if(db) sqlite3_close(db);}

int64_t InstallJournal::begin(const std::string& identifier,const std::string& target,
                              const std::string& version) {
    if(identifier.empty() || target.empty() || target.front()!='/')
        throw std::invalid_argument("Expected package id and absolute target");
    Statement insert(db,"INSERT INTO install_attempt(identifier,target,version,phase) VALUES(?,?,?,0)");
    insert.text(1,identifier); insert.text(2,target); insert.text(3,version);
    insert.step(); // unique index rejects a second active attempt
    return sqlite3_last_insert_rowid(db);
}

void InstallJournal::advance(int64_t id,Phase expected,Phase next,const std::string& detail) {
    if (!permitted(expected,next) ||
        ((next==Phase::Failed || next==Phase::NeedsReview || next==Phase::Reconciled) && detail.empty()))
        throw std::invalid_argument("Invalid install phase transition");
    Statement update(db,"UPDATE install_attempt SET phase=?,detail=?,updated_at=CURRENT_TIMESTAMP "
                        "WHERE id=? AND phase=?");
    update.integer(1,static_cast<int>(next)); update.text(2,detail);
    update.integer(3,id); update.integer(4,static_cast<int>(expected));
    update.step();
    if(sqlite3_changes(db)!=1) throw std::runtime_error("Stale install attempt phase");
}

bool InstallJournal::unresolved(Attempt& result) const {
    Statement query(db,"SELECT id,identifier,target,version,phase,detail FROM install_attempt "
                       "WHERE phase IN (0,1,2,5)");
    if(query.step()==SQLITE_DONE) return false;
    Attempt a;
    a.id=sqlite3_column_int64(query.stmt,0);
    a.identifier=query.getText(1); a.target=query.getText(2); a.version=query.getText(3);
    a.phase=static_cast<Phase>(sqlite3_column_int(query.stmt,4)); a.detail=query.getText(5);
    result=std::move(a);
    return true;
}
}
