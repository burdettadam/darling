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
    void image(int i,const ReceiptImage& value) {
        int status;
        if (!value.present) status=sqlite3_bind_null(stmt,i);
        else {
            if (value.bytes.size()>64u*1024u*1024u)
                throw std::runtime_error("Receipt exceeds journal limit");
            static const uint8_t empty=0;
            status=sqlite3_bind_blob(stmt,i,value.bytes.empty()?&empty:value.bytes.data(),
                static_cast<int>(value.bytes.size()),SQLITE_TRANSIENT);
        }
        if(status!=SQLITE_OK) fail(db,"Bind receipt image");
    }
    ReceiptImage getImage(int i) {
        ReceiptImage result;
        if(sqlite3_column_type(stmt,i)==SQLITE_NULL) return result;
        result.present=true;
        int n=sqlite3_column_bytes(stmt,i);
        if(n<0 || n>64*1024*1024) throw std::runtime_error("Invalid receipt image size");
        auto b=static_cast<const uint8_t*>(sqlite3_column_blob(stmt,i));
        if(n) { if(!b) fail(db,"Read receipt image"); result.bytes.assign(b,b+n); }
        return result;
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

std::string phaseName(Phase p) {
    switch(p){case Phase::Prepared:return "prepared";case Phase::Applying:return "applying";
    case Phase::Publishing:return "publishing";case Phase::Committed:return "committed";
    case Phase::Failed:return "failed";case Phase::NeedsReview:return "needs-review";
    case Phase::Reconciled:return "reconciled";}
    return "unknown";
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
        int v;
        {
            Statement version(db,"PRAGMA user_version");
            if (version.step()!=SQLITE_ROW) fail(db,"Read journal schema version");
            v=sqlite3_column_int(version.stmt,0);
            if (v!=0 && v!=1 && v!=2 && v!=3) throw std::runtime_error("Unsupported journal schema version");
        }
        execute(db,
            "CREATE TABLE IF NOT EXISTS install_attempt("
            "id INTEGER PRIMARY KEY, identifier TEXT NOT NULL, target TEXT NOT NULL,"
            "version TEXT NOT NULL, phase INTEGER NOT NULL CHECK(phase BETWEEN 0 AND 6),"
            "detail TEXT NOT NULL DEFAULT '',"
            "operation INTEGER NOT NULL DEFAULT 0 CHECK(operation BETWEEN 0 AND 2),"
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,"
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);"
            // A partial unique index makes admission atomic across processes.
            "CREATE UNIQUE INDEX IF NOT EXISTS one_unresolved_install "
            "ON install_attempt((1)) WHERE phase IN (0,1,2,5);"
            "CREATE TABLE IF NOT EXISTS receipt_snapshot("
            "attempt_id INTEGER PRIMARY KEY REFERENCES install_attempt(id),"
            "before_plist BLOB,before_bom BLOB,after_plist BLOB,after_bom BLOB);"
            "CREATE TRIGGER IF NOT EXISTS drop_terminal_snapshot AFTER UPDATE OF phase "
            "ON install_attempt WHEN NEW.phase IN (3,4,6) BEGIN "
            "DELETE FROM receipt_snapshot WHERE attempt_id=NEW.id; END;"
            "");
        if(v==1 || v==2) execute(db,"ALTER TABLE install_attempt ADD COLUMN operation INTEGER NOT NULL DEFAULT 0 CHECK(operation BETWEEN 0 AND 2)");
        execute(db,"PRAGMA user_version=3");
        execute(db,"COMMIT");
    } catch (...) {
        if (db) { sqlite3_exec(db,"ROLLBACK",nullptr,nullptr,nullptr); sqlite3_close(db); db=nullptr; }
        throw;
    }
}
InstallJournal::~InstallJournal(){if(db) sqlite3_close(db);}

void InstallJournal::requireResolved() const {
    Attempt pending;
    if (unresolved(pending))
        throw std::runtime_error("Unresolved installation attempt "+std::to_string(pending.id)+
            " ("+phaseName(pending.phase)+"). Run installer-journal status");
}

int64_t InstallJournal::begin(const std::string& identifier,const std::string& target,
                              const std::string& version,Operation operation) {
    if(identifier.empty() || target.empty() || target.front()!='/' ||
            static_cast<int>(operation)<0 || static_cast<int>(operation)>2)
        throw std::invalid_argument("Expected package id and absolute target");
    // Report the durable attempt instead of a SQLite index name. The
    // unique index still arbitrates concurrent inserts after this read.
    requireResolved();
    Statement insert(db,"INSERT INTO install_attempt(identifier,target,version,phase,operation) VALUES(?,?,?,0,?)");
    insert.text(1,identifier); insert.text(2,target); insert.text(3,version); insert.integer(4,static_cast<int>(operation));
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
    Statement query(db,"SELECT id,identifier,target,version,phase,detail,operation FROM install_attempt "
                       "WHERE phase IN (0,1,2,5)");
    if(query.step()==SQLITE_DONE) return false;
    Attempt a;
    a.id=sqlite3_column_int64(query.stmt,0);
    a.identifier=query.getText(1); a.target=query.getText(2); a.version=query.getText(3);
    a.phase=static_cast<Phase>(sqlite3_column_int(query.stmt,4)); a.detail=query.getText(5);
    a.operation=static_cast<Operation>(sqlite3_column_int(query.stmt,6));
    result=std::move(a);
    return true;
}
void InstallJournal::stageReceipts(int64_t id,const ReceiptSnapshot& snapshot) {
    Statement insert(db,"INSERT INTO receipt_snapshot "
        "(attempt_id,before_plist,before_bom,after_plist,after_bom) "
        "SELECT id,?,?,?,? FROM install_attempt WHERE id=? AND phase=0");
    insert.image(1,snapshot.before.plist); insert.image(2,snapshot.before.bom);
    insert.image(3,snapshot.after.plist); insert.image(4,snapshot.after.bom);
    insert.integer(5,id);
    insert.step();
    if(sqlite3_changes(db)!=1) throw std::runtime_error("Cannot stage receipt pair");
}
bool InstallJournal::loadReceipts(int64_t id,ReceiptSnapshot& out) const {
    Statement query(db,"SELECT before_plist,before_bom,after_plist,after_bom "
        "FROM receipt_snapshot WHERE attempt_id=?");
    query.integer(1,id);
    if(query.step()==SQLITE_DONE) return false;
    ReceiptSnapshot value;
    value.before.plist=query.getImage(0); value.before.bom=query.getImage(1);
    value.after.plist=query.getImage(2); value.after.bom=query.getImage(3);
    out=std::move(value);
    return true;
}

}

