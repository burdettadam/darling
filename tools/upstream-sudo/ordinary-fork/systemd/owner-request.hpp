// SPDX-License-Identifier: GPL-3.0-or-later
// Private VM fixture. Only the checker's direct ordinary child can request
// the fixed probe. A request is never a production startup grant.
#pragma once
#include <darlingserver/supervisor-endpoint.hpp>
#include <darlingserver/supervisor-request-watch.hpp>
#include <darlingserver/supervisor-transport.hpp>
#include <sys/wait.h>
#include <signal.h>
#include <poll.h>

namespace Trial {
using namespace DarlingServer;
namespace Endpoint = SupervisorEndpoint;
namespace Transport = SupervisorTransport;
using Request = Transport::RequestLifetime;
using Clock = NativeWorkContext::Clock;
using namespace std::chrono_literals;

constexpr char busy = 'B', pending = 'P', complete = 'F';
constexpr auto purpose = Endpoint::Purpose::Start;

inline bool cancelled() {
    pollfd control{STDIN_FILENO, POLLIN, 0};
    return poll(&control, 1, 0) != 0;
}

inline int exchange(FD& socket, ucred peer, bool (*stop)()) {
    // Only the first reply has the dispatch deadline. Never replay the
    // marker, even if the completion packet is lost.
    const auto start = Clock::now();
    const auto work = NativeWorkContext{}.withCancellation(stop);
    bool sent = false;
    char answer = 0;
    Transport::Reply reply;
    auto result = Transport::exchange(work.withDeadline(start + 4s), socket.fd(), peer,
        &Request::startMarker, 1, &answer, 1, 0, -1, reply, sent);
    if (!result.succeeded()) return stop() ? 2 : 1;
    if (answer == busy) return 3;
    if (answer != pending) return 1;

    const auto finish = work.withDeadline(start + 185s);
    if (!Transport::waitCapture(finish, socket.fd(), -1, reply.peer.fd(), POLLIN).succeeded())
        return stop() ? 2 : 1;
    std::array<FD, 1> none;
    if (receiveSupervisorPacketN(socket.fd(), peer, &answer, 1, 0, none) ||
        answer != complete || Transport::supervisorStatus(reply.peer.fd())) return 1;
    if (!finish.checkpoint().succeeded()) return stop() ? 2 : 1;
    return 0;
}

inline int client() {
    if (getuid() != 1000 || getgid() != 1000) return 1;
    FD directory(open("/trial", O_DIRECTORY | O_PATH | O_NOFOLLOW | O_CLOEXEC));
    FD node(openat(directory.fd(), Endpoint::nameFor(purpose), O_PATH | O_NOFOLLOW | O_CLOEXEC));
    FD socket;
    ucred peer{};
    if (Endpoint::connectPinned(node.fd(), socket) || readChannelPeer(socket.fd(), peer) ||
        peer.pid != getppid() || peer.uid || peer.gid) return 1;

    return exchange(socket, peer, cancelled);
}

class Requester {
    pid_t child = -1;
    int outcome = 1;
protected:
    Request request;
    SupervisorEvent::RequestWatch watch;

    static int receive(const Request& peer, void*) {
        return peer.receiveOrdinaryMarker(Request::startMarker);
    }

    static void disconnect(void* data) {
        static_cast<Requester*>(data)->lost = true;
    }

public:
    bool lost = false;
    Requester() = default;
    Requester(const Requester&) = delete;
    ~Requester() {
        if (child > 0) {
            kill(child, SIGKILL);
            while (waitpid(child, nullptr, 0) < 0 && errno == EINTR) {}
        }
    }

    int reap() {
        if (child <= 0) return outcome;
        pollfd process{request.process(), POLLIN, 0};
        if (poll(&process, 1, 4000) != 1 || !(process.revents & POLLIN)) return 1;
        int status;
        pid_t rc;
        do { rc = waitpid(child, &status, 0); } while (rc < 0 && errno == EINTR);
        child = -1;
        if (rc > 0 && WIFEXITED(status)) outcome = WEXITSTATUS(status);
        return outcome;
    }

    bool begin(sd_event* loop) {
        struct stat st;
        if (fstat(STDIN_FILENO, &st) || !S_ISFIFO(st.st_mode) || cancelled()) return false;
        FD directory(open("/trial", O_DIRECTORY | O_PATH | O_NOFOLLOW | O_CLOEXEC)), listener, socket;
        if (Endpoint::listenAt(directory.fd(), 1000, listener, purpose)) return false;
        child = fork();
        if (!child) {
            alarm(190);
            execl("/usr/bin/setpriv", "setpriv", "--reuid=1000", "--regid=1000",
                "--clear-groups", "--no-new-privs", "/trial/owner-job", "request", nullptr);
            _exit(1);
        }
        pollfd incoming{listener.fd(), POLLIN, 0};
        bool accepted = child > 0 && poll(&incoming, 1, 4000) == 1 &&
            !Endpoint::acceptReady(listener.fd(), socket);
        if (unlinkat(directory.fd(), Endpoint::nameFor(purpose), 0) || !accepted) return false;
        ucred peer{child, 1000, 1000};
        if (request.retain(socket.fd(), peer, Request::Check::OrdinaryIds)) return false;
        if (watch.attach(loop, request, 185s, receive, disconnect, this) < 0) return false;
        while (!lost && !watch.received()) {
            auto left = std::chrono::duration_cast<std::chrono::microseconds>(
                dispatchDeadline() - Clock::now()).count();
            if (left <= 0 || sd_event_run(loop, left) <= 0) return false;
        }
        return dispatchable();
    }

    void detach() { watch.reset(); }

    Clock::time_point dispatchDeadline() const { return request.retainedAt() + 4s; }

    bool dispatchable() const {
        return !lost && watch.live(1000, 1000) && Clock::now() < dispatchDeadline();
    }

    bool notify(char value) const {
        return (value == complete ? !lost && watch.live(1000, 1000) : dispatchable()) &&
            send(request.channel(), &value, 1, MSG_NOSIGNAL | MSG_DONTWAIT) == 1;
    }
};
}
