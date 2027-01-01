// SPDX-License-Identifier: GPL-3.0-or-later
// Source-built, unprivileged guest microbenchmarks. No production hooks.
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <mach/mach.h>
#endif

static uint64_t now_ns(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(1);
    }
    return (uint64_t)ts.tv_sec * 1000000000 + (uint64_t)ts.tv_nsec;
}

static int metadata(const char *path)
{
    struct stat st;
    return stat(path, &st) == 0 && S_ISREG(st.st_mode) && st.st_size >= 64 ? 0 : -1;
}

static int file_io(const char *path)
{
    unsigned char buf[64];
    int fd = open(path, O_RDONLY);
    if (fd < 0)
        return -1;
    size_t have = 0;
    while (have < sizeof(buf)) {
        ssize_t n = read(fd, buf + have, sizeof(buf) - have);
        if (n < 0 && errno == EINTR)
            continue;
        if (n <= 0)
            break;
        have += (size_t)n;
    }
    int closed = close(fd);
    if (closed || have != sizeof(buf))
        return -1;
    for (size_t i = 0; i < sizeof(buf); ++i)
        if (buf[i] != (unsigned char)i)
            return -1;
    return 0;
}

static int library(const char *path)
{
    void *handle = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!handle)
        return -1;
    int (*probe)(void) = (int (*)(void))dlsym(handle, "darling_profile_value");
    int ok = probe && probe() == 42;
    return dlclose(handle) == 0 && ok ? 0 : -1;
}

#ifdef __APPLE__
static mach_port_t port = MACH_PORT_NULL;
static int ipc(const char *unused)
{
    (void)unused;
    struct message {
        mach_msg_header_t header;
        uint32_t value;
    } message = {0};
    struct {
        struct message message;
        mach_msg_max_trailer_t trailer;
    } received = {0};
    message.header.msgh_bits = MACH_MSGH_BITS(MACH_MSG_TYPE_COPY_SEND, 0);
    message.header.msgh_size = sizeof(message);
    message.header.msgh_remote_port = port;
    message.header.msgh_id = 812;
    message.value = 0x12345678;
    if (mach_msg(&message.header, MACH_SEND_MSG | MACH_SEND_TIMEOUT,
                 sizeof(message), 0, MACH_PORT_NULL, 1000, MACH_PORT_NULL) != MACH_MSG_SUCCESS)
        return -1;
    if (mach_msg(&received.message.header, MACH_RCV_MSG | MACH_RCV_TIMEOUT,
                 0, sizeof(received), port, 1000, MACH_PORT_NULL) != MACH_MSG_SUCCESS)
        return -1;
    return received.message.header.msgh_id == message.header.msgh_id &&
        received.message.header.msgh_size == sizeof(message) &&
        received.message.value == message.value ? 0 : -1;
}
#endif

static int measure(const char *name, const char *path, unsigned long iterations,
                   int (*operation)(const char *))
{
    for (unsigned long i = 0; i < 100; ++i)
        if (operation(path))
            return -1;
    for (unsigned sample = 0; sample < 12; ++sample) {
        uint64_t start = now_ns();
        for (unsigned long i = 0; i < iterations; ++i)
            if (operation(path))
                return -1;
        uint64_t end = now_ns();
        if (end <= start)
            return -1;
        printf("%s,%u,%lu,%.3f\n", name, sample, iterations,
               (double)(end - start) / iterations);
    }
    return 0;
}

int main(int argc, char *argv[])
{
    char *end = NULL;
    unsigned long iterations = argc == 4 ? strtoul(argv[3], &end, 10) : 0;
    if (argc != 4 || !iterations || iterations > 100000 || *end) {
        fprintf(stderr, "usage: %s stat|read|dyld|ipc INPUT ITERATIONS\n", argv[0]);
        return 2;
    }
    int (*operation)(const char *) = NULL;
    if (!strcmp(argv[1], "stat"))
        operation = metadata;
    else if (!strcmp(argv[1], "read"))
        operation = file_io;
    else if (!strcmp(argv[1], "dyld"))
        operation = library;
#ifdef __APPLE__
    else if (!strcmp(argv[1], "ipc")) {
        if (mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &port) != KERN_SUCCESS)
            return 1;
        if (mach_port_insert_right(mach_task_self(), port, port, MACH_MSG_TYPE_MAKE_SEND) != KERN_SUCCESS) {
            mach_port_destroy(mach_task_self(), port);
            return 1;
        }
        operation = ipc;
    }
#endif
    if (!operation) {
        fprintf(stderr, "unsupported workload: %s\n", argv[1]);
        return 2;
    }
    puts("workload,sample,iterations,ns_per_op");
    int result = measure(argv[1], argv[2], iterations, operation);
#ifdef __APPLE__
    if (port != MACH_PORT_NULL && mach_port_destroy(mach_task_self(), port) != KERN_SUCCESS)
        result = -1;
#endif
    if (result)
        fprintf(stderr, "workload failed: %s; discard incomplete samples\n", argv[1]);
    return result ? 1 : 0;
}
