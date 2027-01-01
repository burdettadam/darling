// SPDX-License-Identifier: GPL-3.0-or-later
// Link the actual pinned darlingserver MessageQueue on native Linux.
#include <darlingserver/message.hpp>
#include <chrono>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <system_error>
#include <utility>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

using namespace DarlingServer;
using Clock = std::chrono::steady_clock;

struct Socket {
    int fd = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    Socket() {
        if (fd < 0) throw std::system_error(errno, std::generic_category(), "socket");
    }
    ~Socket() { close(fd); }
    Socket(const Socket&) = delete;
    Socket& operator=(const Socket&) = delete;
};

static void check(bool condition, const char* what) {
    if (!condition) throw std::runtime_error(what);
}

static void trial(int sender, int receiver, const Address& address, MessageQueue& queue,
                  unsigned batch, bool direct, uint64_t& sequence) {
    const uint64_t first = sequence;
    for (unsigned i = 0; i < batch; ++i) {
        Message msg(64, 0);
        std::memcpy(msg.data().data(), &sequence, sizeof(sequence));
        msg.setAddress(address);
        ++sequence;
        if (direct) queue.pushAndSend(std::move(msg), sender);
        else queue.push(std::move(msg));
    }
    if (!direct) queue.sendMany(sender);
    check(queue.empty(), "unexpected backpressure");
    for (unsigned i = 0; i < batch; ++i) {
        uint64_t payload[8];
        check(recv(receiver, payload, sizeof(payload), MSG_DONTWAIT) == sizeof(payload),
              "message missing or wrong size");
        check(payload[0] == first + i, "message out of order");
    }
}

int main(int argc, char** argv) {
    try {
        char* end = nullptr;
        unsigned long iterations = argc == 3 ? std::strtoul(argv[2], &end, 10) : 0;
        check(iterations > 0 && iterations <= 100000 && !*end, "usage: server-queue-profile SOCKET_PATH ITERATIONS");
        Socket sender, receiver;
        sockaddr_un raw{};
        raw.sun_family = AF_UNIX;
        check(std::strlen(argv[1]) < sizeof(raw.sun_path), "socket path too long");
        std::strcpy(raw.sun_path, argv[1]);
        if (bind(receiver.fd, reinterpret_cast<sockaddr*>(&raw), sizeof(raw)) != 0)
            throw std::system_error(errno, std::generic_category(), "bind");
        const Address address(raw);
        Message::initializeServerCredentials();
        std::puts("workload,sample,iterations,ns_per_op");
        for (auto batch: {1u, 8u}) {
            for (bool direct: {true, false}) {
                if (direct && batch != 1) continue;
                MessageQueue queue;
                uint64_t sequence = 0;
                const char* name = direct ? "direct_1" : batch == 1 ? "queued_1" : "queued_8";
                for (unsigned i = 0; i < 100; ++i)
                    trial(sender.fd, receiver.fd, address, queue, batch, direct, sequence);
                for (unsigned sample = 0; sample < 12; ++sample) {
                    const auto start = Clock::now();
                    for (unsigned long i = 0; i < iterations; ++i)
                        trial(sender.fd, receiver.fd, address, queue, batch, direct, sequence);
                    const double elapsed = std::chrono::duration<double, std::nano>(Clock::now() - start).count();
                    std::printf("%s,%u,%lu,%.3f\n", name, sample, iterations * batch, elapsed / (iterations * batch));
                }
            }
        }
    } catch (const std::exception& e) {
        std::fprintf(stderr, "%s\n", e.what());
        return 1;
    }
}
