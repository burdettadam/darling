// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise the native fixture's exact one-byte releases on an ordinary pipe.
#include <atomic>
#include <cassert>
#include <cerrno>
#include <chrono>
#include <poll.h>
#include <stdexcept>
#include <thread>
#include <unistd.h>

namespace {
std::atomic<unsigned> checks{0};
unsigned polls, reads;
bool expire;

// Interrupt the first wait and the first read. All subsequent operations
// use the pipe, including the readiness check after an interrupted read.
int interruptedPoll(pollfd* fds, nfds_t count, int timeout) {
    if (++polls == 1) {
        assert(timeout > 0);
        if (expire) std::this_thread::sleep_for(std::chrono::milliseconds(timeout + 1));
        errno = EINTR;
        return -1;
    }
    return ::poll(fds, count, timeout);
}

ssize_t interruptedRead(int fd, void* data, size_t size) {
    if (++reads == 1) {
        errno = EINTR;
        return -1;
    }
    return ::read(fd, data, size);
}

#define poll interruptedPoll
#define read interruptedRead
#include "phase.inc"
#undef read
#undef poll

void check(char expected, char sent, bool expired = false) {
    polls = reads = 0;
    expire = expired;
    int fds[2];
    assert(pipe(fds) == 0);
    if (sent) assert(write(fds[1], &sent, 1) == 1);
    assert(close(fds[1]) == 0);
    bool accepted = false;
    try {
        expectByte(fds[0], expected, expired ? 10 : 1000);
        accepted = true;
    } catch (const std::runtime_error&) {}
    assert(accepted == (!expired && sent == expected));
    if (expired) {
        char pending = 0;
        assert(polls == 1 && !reads);
        assert(::read(fds[0], &pending, 1) == 1 && pending == sent);
    } else if (sent) {
        assert(polls == 3 && reads == 2);
    } else {
        assert(polls == 2 && !reads);
    }
    assert(close(fds[0]) == 0);
}
}

int main() {
    check('B', 'B');
    check('R', 'R');
    check('B', 'R');
    check('R', 0);
    check('R', 'R', true);
}
