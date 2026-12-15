// SPDX-License-Identifier: GPL-3.0-or-later
// Start at an established A Bind route. No request, admission or guest model.
#include "native-submission-observer.hpp"
#include <darlingserver/exec-startup.h>
#include <darlingserver/rpc.h>
#include <atomic>
#include <cassert>
#include <cerrno>
#include <cstring>
#include <mutex>
#include <string_view>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

namespace {
bool sending = false;
unsigned reads = 0, callbacks = 0;
std::string_view scenario;
}

namespace DarlingServer {
class Call;
class BlockingCancellationDomain;
struct BlockingWorkProvenance {};
// Flag any owner read inside the wrapped syscall, even if no callback fires.
// Avoid deliberately taking a recursive shared_mutex lock in the test.
class Process {
public:
    int id() const { return getpid(); }
    int nsid() const { return id(); }
    uint64_t eternalID() const { return 21; }
    bool isDead() const { assert(!sending); ++reads; return false; }
};
class Thread : public Process {
public:
    std::shared_ptr<Process> owner;
    std::shared_ptr<Process> process() const { return owner; }
    uint64_t eternalID() const { return 22; }
};
}

#include "observer.inc"

using namespace NativeSubmissionObserver;

static bool stage(ReturnStage kind, const ReturningSnapshot& value) noexcept {
    assert(!sending && kind == ReturnStage::BindSent);
    ++callbacks;
    assert(callbacks == 1 && !value.failed && value.bind_sent_stage_count == 1);
    const auto& rpc = value.attempt_a.rpc[rpcIndex(ReturnRpc::Bind)];
    assert(rpc.destination_matched && rpc.sent_replies == 1 && rpc.reply_code == 0);
    assert(value.process_thread_alive == (scenario != "expired"));
    // The one-shot has already been consumed and the observer lock released.
    assert(dispatchReturningStages());
    return value.process_thread_alive && scenario != "rejected";
}

int main(int argc, char** argv) {
    assert(argc == 2);
    scenario = argv[1];
    auto process = std::make_shared<Process>();
    auto thread = std::make_shared<Thread>();
    thread->owner = process;
    assert(armReturning(process, thread, getpid(), stage));
    reads = 0;

    int fd = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    assert(fd >= 0);
    auto& route = observer.returnRoutes[0];
    route.address.sun_family = AF_UNIX;
    auto* address = reinterpret_cast<sockaddr*>(&route.address);
    assert(bind(fd, address, sizeof(sa_family_t)) == 0); // Linux autobind
    route.addressSize = sizeof(route.address);
    assert(getsockname(fd, address, &route.addressSize) == 0);
    route.number = dserver_callnum_exec_startup;
    route.kind = ReturnRpc::Bind;
    observer.returnRouteCount = 1;
    observer.returned.bind_gate_count = scenario == "ungated" ? 0 : 1;
    auto& row = observer.returned.attempt_a;
    row.pending_selected_observed = true;
    row.rpc[rpcIndex(ReturnRpc::Checkout)].sent_replies = 1;

    dserver_rpc_reply_exec_startup_t reply{};
    reply.header.number = route.number;
    reply.body.contract_version = DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
    reply.body.disposition = dserver_exec_startup_ordinary_restore;
    reply.body.runtime_root[0] = '/';
    reply.body.runtime_root_length = scenario == "invalid" ? 0 : 1;
    unsigned char original[sizeof(reply)];
    std::memcpy(original, &reply, sizeof(reply));
    iovec data{&reply, sizeof(reply)};
    mmsghdr message{};
    message.msg_hdr.msg_name = address;
    message.msg_hdr.msg_namelen = route.addressSize;
    message.msg_hdr.msg_iov = &data;
    message.msg_hdr.msg_iovlen = 1;
    if (scenario == "accepted") {
        sending = true;
        assert(sendmmsg(-1, &message, 1, 0) == -1 && errno == EBADF);
        sending = false;
        assert(dispatchReturningStages() && !route.sent && !callbacks && !reads);

        // A short batch accepted only the unrelated datagram. The valid
        // Bind behind the undeliverable entry must remain available for retry.
        mmsghdr batch[]{message, message, message};
        dserver_rpc_replyhdr_t other{};
        other.number = dserver_callnum_exec_checkin;
        iovec unrelated{&other, sizeof(other)};
        batch[0].msg_hdr.msg_iov = &unrelated;
        batch[1].msg_hdr.msg_name = nullptr;
        batch[1].msg_hdr.msg_namelen = 0;
        sending = true;
        assert(sendmmsg(fd, batch, 3, MSG_DONTWAIT) == 1);
        sending = false;
        assert(recv(fd, &other, sizeof(other), MSG_DONTWAIT | MSG_TRUNC) == sizeof(other));
        assert(dispatchReturningStages() && !route.sent && !callbacks && !reads);
    }
    for (int i = 0; i < (scenario == "duplicate" ? 2 : 1); ++i) {
        sending = true;
        assert(sendmmsg(fd, &message, 1, MSG_DONTWAIT) == 1);
        sending = false;
        assert(!reads && !callbacks && message.msg_len == sizeof(reply));
        dserver_rpc_reply_exec_startup_t received{};
        assert(recv(fd, &received, sizeof(received), MSG_DONTWAIT | MSG_TRUNC) == sizeof(reply));
        assert(!std::memcmp(&received, original, sizeof(original)));
    }
    assert(close(fd) == 0);
    if (scenario == "expired") thread.reset();
    const bool accepted = scenario == "accepted";
    assert(dispatchReturningStages() == accepted);
    assert(dispatchReturningStages() == accepted);
    const bool delivered = accepted || scenario == "expired" || scenario == "rejected";
    assert(callbacks == unsigned(delivered));
    assert(observer.returned.bind_sent_stage_count == callbacks);
    if (accepted) assert(reads == 2);
    unsigned failure = accepted ? 0u : scenario == "duplicate" ? DuplicateReply :
        scenario == "invalid" ? ReplyEnvelope : scenario == "ungated" ? ReturnOrder : ReturnGate;
    assert(observer.failure == failure);
}
