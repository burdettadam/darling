// SPDX-License-Identifier: GPL-2.0-or-later
#include "ReceiptTransaction.h"
#include <algorithm>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <stdexcept>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>

namespace installerinfra {
namespace {
void error(const char* what){throw std::runtime_error(std::string(what)+": "+strerror(errno));}
struct Fd {
    int fd;
    explicit Fd(int f):fd(f){}
    ~Fd(){if(fd>=0) close(fd);}
};
std::string path(const std::string& dir,const std::string& id,const char* suffix) {
    if(dir.empty() || id.empty() || id=="." || id==".." ||
            id.find('/')!=std::string::npos || id.find('\0')!=std::string::npos)
        throw std::invalid_argument("Invalid receipt location");
    return dir+"/"+id+suffix;
}
ReceiptImage readImage(const std::string& p) {
    Fd fd(open(p.c_str(),O_RDONLY|O_NOFOLLOW|O_CLOEXEC));
    if(fd.fd<0) {if(errno==ENOENT)return {};error("Open receipt");}
    struct stat st;
    if(fstat(fd.fd,&st)!=0)error("Stat receipt");
    if(!S_ISREG(st.st_mode)||st.st_size<0||st.st_size>64*1024*1024)
        throw std::runtime_error("Unsupported receipt size or type");
    ReceiptImage out;
    out.present=true;out.bytes.resize(static_cast<size_t>(st.st_size));
    size_t done=0;
    while(done<out.bytes.size()) {
        ssize_t n=read(fd.fd,out.bytes.data()+done,out.bytes.size()-done);
        if(n<0&&errno==EINTR)continue;
        if(n<=0)throw std::runtime_error("Incomplete receipt snapshot");
        done+=static_cast<size_t>(n);
    }
    char extra;
    ssize_t n;
    do {n=read(fd.fd,&extra,1);} while(n<0&&errno==EINTR);
    if(n!=0)throw std::runtime_error("Receipt changed during snapshot");
    return out;
}
void publish(const std::string& p,const ReceiptImage& image) {
    if(!image.present) {
        if(unlink(p.c_str())!=0&&errno!=ENOENT)error("Remove receipt");
        return;
    }
    std::string templ=p+".tmp.XXXXXX";
    std::vector<char> name(templ.begin(),templ.end());name.push_back(0);
    Fd fd(mkstemp(name.data()));if(fd.fd<0)error("Stage receipt");
    try {
        size_t done=0;
        while(done<image.bytes.size()) {
            ssize_t n=write(fd.fd,image.bytes.data()+done,std::min<size_t>(65536,image.bytes.size()-done));
            if(n<0&&errno==EINTR)continue;
            if(n<=0)error("Write receipt");
            done+=static_cast<size_t>(n);
        }
        if(fchmod(fd.fd,0644)!=0||fsync(fd.fd)!=0)error("Sync receipt");
        int status=close(fd.fd);fd.fd=-1;if(status!=0)error("Close receipt");
        if(rename(name.data(),p.c_str())!=0)error("Publish receipt");
    }catch(...){unlink(name.data());throw;}
}
}
JournalLease::JournalLease(const std::string& database) {
    Fd lock(open((database+".lock").c_str(),O_RDWR|O_CREAT|O_CLOEXEC|O_NOFOLLOW,0600));
    if(lock.fd<0)error("Open install journal lease");
    if(flock(lock.fd,LOCK_EX|LOCK_NB)!=0)error("Installer or recovery is active");
    fd=lock.fd;lock.fd=-1;
}
JournalLease::~JournalLease(){if(fd>=0)close(fd);}
ReceiptPair readReceiptPair(const std::string& dir,const std::string& id) {
    ReceiptPair pair;pair.plist=readImage(path(dir,id,".plist"));pair.bom=readImage(path(dir,id,".bom"));return pair;
}
void publishReceiptPair(const std::string& dir,const std::string& id,const ReceiptPair& pair) {
    Fd directory(open(dir.c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC));
    if(directory.fd<0)error("Open receipt directory");
    // Publish the BOM before the plist (the externally visible receipt marker).
    publish(path(dir,id,".bom"),pair.bom);
    publish(path(dir,id,".plist"),pair.plist);
    if(fsync(directory.fd)!=0)error("Sync receipt directory");
}
void replayReceiptPair(const std::string& dir,const std::string& identifier,
                       const ReceiptSnapshot& snapshot,bool finish) {
    const auto current=readReceiptPair(dir,identifier);
    auto same=[](const ReceiptImage& a,const ReceiptImage& b){
        return a.present==b.present && a.bytes==b.bytes;
    };
    if ((!same(current.plist,snapshot.before.plist)&&!same(current.plist,snapshot.after.plist)) ||
        (!same(current.bom,snapshot.before.bom)&&!same(current.bom,snapshot.after.bom)))
        throw std::runtime_error("Receipt changed outside this attempt; manual reconciliation required");
    publishReceiptPair(dir,identifier,finish?snapshot.after:snapshot.before);
}
std::string phaseName(Phase p) {
    switch(p){case Phase::Prepared:return "prepared";case Phase::Applying:return "applying";
    case Phase::Publishing:return "publishing";case Phase::Committed:return "committed";
    case Phase::Failed:return "failed";case Phase::NeedsReview:return "needs-review";
    case Phase::Reconciled:return "reconciled";}
    return "unknown";
}
}
