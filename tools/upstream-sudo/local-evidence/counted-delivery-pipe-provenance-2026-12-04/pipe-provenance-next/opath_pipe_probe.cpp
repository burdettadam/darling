#define _GNU_SOURCE 1
#include <cerrno>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <poll.h>
#include <sys/stat.h>
#include <unistd.h>
static unsigned checks;
static void require(bool ok, const char* what) { ++checks; if (!ok) { std::fprintf(stderr, "FAIL: %s (errno=%d)\n", what, errno); std::exit(1); } }
static int pin(int fd) { char path[64]; std::snprintf(path,sizeof(path),"/proc/self/fd/%d",fd); return open(path,O_PATH|O_CLOEXEC); }
static bool same(int fd, const struct stat& identity) { struct stat s{}; return !fstat(fd,&s) && s.st_dev==identity.st_dev && s.st_ino==identity.st_ino && S_ISFIFO(s.st_mode); }
int main() {
  std::signal(SIGPIPE,SIG_IGN);
  for(unsigned round=0;round<16;++round) {
    int p[2]; require(!pipe2(p,O_CLOEXEC|O_NONBLOCK),"create reader-side probe");
    struct stat s{}; require(!fstat(p[0],&s),"capture pipe identity");
    int identity=pin(p[0]); require(identity>=0,"open O_PATH identity pin");
    require((fcntl(identity,F_GETFL)&O_PATH)!=0,"pin is O_PATH");
    require((fcntl(identity,F_GETFD)&FD_CLOEXEC)!=0,"pin is CLOEXEC");
    require(same(identity,s),"pin identifies pipe inode");
    int alias=fcntl(p[1],F_DUPFD_CLOEXEC,0); require(alias>=0,"retain writer alias");
    require(!close(p[1]),"close original writer");
    pollfd r{p[0],POLLIN|POLLHUP,0}; require(poll(&r,1,0)==0,"writer alias keeps EOF pending");
    require(!close(alias),"close final writer");
    r.revents=0; require(poll(&r,1,0)==1 && (r.revents&POLLHUP),"O_PATH does not suppress HUP");
    char c; require(read(p[0],&c,1)==0,"O_PATH does not suppress EOF");
    require(!close(p[0]),"close final reader");
    require(same(identity,s),"identity survives final endpoint close");
    require(!close(identity),"release identity pin");
    require(!pipe2(p,O_CLOEXEC|O_NONBLOCK),"create writer-side probe");
    require(!fstat(p[1],&s),"capture second identity"); identity=pin(p[1]); require(identity>=0,"pin writer path");
    require(!close(p[0]),"close final reader with pin present");
    pollfd w{p[1],POLLOUT|POLLERR,0}; require(poll(&w,1,0)==1 && (w.revents&POLLERR),"O_PATH does not suppress reader loss");
    errno=0; require(write(p[1],"x",1)==-1 && errno==EPIPE,"O_PATH does not suppress EPIPE");
    require(!close(p[1]),"close final writer"); require(same(identity,s),"writer pin retains identity only");
    require(!close(identity),"retire pin after all endpoints");
  }
  std::printf("PASS: %u native O_PATH pipe lifetime checks (16 bounded rounds)\n",checks);
}
