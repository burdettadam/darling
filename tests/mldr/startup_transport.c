/* Exercise the actual generated wrapper and native mldr hook definitions.
 * Linux recvmsg(2)'s MSG_CMSG_CLOEXEC is the receipt contract; no fixture hook
 * supplies that capability. This is a transport test, not Server admission. */
#include <dirent.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdbool.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/wait.h>

#include MLDR_RPC_HOOKS_HEADER
#include <darlingserver/rpc.h>
#include <darlingserver/exec-startup.h>
#if MLDR_RPC_ARCHITECTURE_SELECTOR
#include "rpc_arch.h"
static struct load_results transport_image;
int mldr_rpc_architecture(void) { return mldr_rpc_architecture_of(&transport_image); }
#endif

struct sockaddr_un __dserver_socket_address_data;
int __dserver_main_thread_socket_fd = -1;
static int checks, failures;

static void setup_failure(const char* operation) {
    perror(operation);
    exit(2);
}

static void check(bool condition, const char* name) {
    ++checks;
    if (!condition) {
        ++failures;
        printf("FAIL startup transport: %s\n", name);
    }
}

static int fd_count(void) {
    DIR* directory = opendir("/proc/self/fd");
    if (!directory) setup_failure("startup transport fd inventory");
    int count = 0;
    while (readdir(directory)) ++count;
    closedir(directory);
    return count;
}

static void bind_endpoint(int socket, struct sockaddr_un* address, char side, int sequence) {
    memset(address, 0, sizeof(*address));
    address->sun_family = AF_UNIX;
    int size = snprintf(address->sun_path + 1, sizeof(address->sun_path) - 1,
        "darling-startup-transport-%ld-%c-%d", (long)getpid(), side, sequence);
    if (size < 0 || (size_t)size >= sizeof(address->sun_path) - 1 ||
        bind(socket, (struct sockaddr*)address, sizeof(*address)) < 0)
        setup_failure("startup transport socket bind");
}

static void send_packet(int socket, const struct sockaddr_un* destination,
    const void* body, size_t size, const int* descriptors, size_t count) {
    union { struct cmsghdr align; char bytes[CMSG_SPACE(2 * sizeof(int))]; } control = {0};
    if (count > 2) abort();
    struct iovec vector = {(void*)body, size};
    struct msghdr message = {0};
    message.msg_name = (void*)destination;
    message.msg_namelen = destination ? sizeof(*destination) : 0;
    message.msg_iov = &vector;
    message.msg_iovlen = 1;
    if (count) {
        message.msg_control = control.bytes;
        message.msg_controllen = CMSG_SPACE(count * sizeof(int));
        struct cmsghdr* header = CMSG_FIRSTHDR(&message);
        header->cmsg_level = SOL_SOCKET;
        header->cmsg_type = SCM_RIGHTS;
        header->cmsg_len = CMSG_LEN(count * sizeof(int));
        memcpy(CMSG_DATA(header), descriptors, count * sizeof(int));
    }
    if (sendmsg(socket, &message, 0) != (ssize_t)size)
        setup_failure("startup transport fixture send");
}

static bool same_object(int left, int right) {
    struct stat a, b;
    return left >= 0 && right >= 0 && fstat(left, &a) == 0 && fstat(right, &b) == 0 &&
        a.st_dev == b.st_dev && a.st_ino == b.st_ino &&
        fcntl(left, F_GETFL) == fcntl(right, F_GETFL);
}

static void check_request(int socket, uint32_t phase) {
    dserver_rpc_call_exec_startup_t request = {0};
    union { struct cmsghdr align; char bytes[CMSG_SPACE(5 * sizeof(int))]; } control = {0};
    struct iovec vector = {&request, sizeof(request)};
    struct msghdr message = {0};
    message.msg_iov = &vector;
    message.msg_iovlen = 1;
    message.msg_control = control.bytes;
    message.msg_controllen = sizeof(control.bytes);
    ssize_t length = recvmsg(socket, &message, MSG_DONTWAIT | MSG_CMSG_CLOEXEC);
    check(length == sizeof(request), "generated call reaches the native socket");
    if (length < 0) return;
    check(!(message.msg_flags & (MSG_TRUNC | MSG_CTRUNC)), "request is complete");
    size_t count = 0;
    for (struct cmsghdr* header = CMSG_FIRSTHDR(&message); header;
        header = CMSG_NXTHDR(&message, header)) {
        if (header->cmsg_level != SOL_SOCKET || header->cmsg_type != SCM_RIGHTS ||
            header->cmsg_len < CMSG_LEN(0)) abort();
        size_t number = (header->cmsg_len - CMSG_LEN(0)) / sizeof(int);
        for (size_t i = 0; i < number; ++i) {
            int descriptor;
            memcpy(&descriptor, (char*)CMSG_DATA(header) + i * sizeof(int), sizeof(int));
            close(descriptor);
        }
        count += number;
    }
    check(request.header.number == dserver_callnum_exec_startup &&
        request.header.pid == getpid() && request.header.tid == (pid_t)syscall(SYS_gettid) &&
        request.header.architecture == dserver_rpc_hooks_get_architecture(),
        "actual hook supplies native caller header");
    check(request.body.process_identity == 11 && request.body.exec_attempt == 29 &&
        request.body.phase == phase, "request preserves identity, attempt, and phase");
    check(count == 4 && request.body.image_fd == 0 && request.body.environment_fd == 1 &&
        request.body.standard_input == 2 && request.body.standard_output == -1 &&
        request.body.standard_error == 3, "request transfers required and optional references");
}

enum reply_case { ADMIT, CONFIRM, REFUSAL, MALFORMED };

static void run_reply_case(enum reply_case mode) {
    int before = fd_count();
    int sockets[2], source[2];
    if (socketpair(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0, sockets) || pipe(source))
        setup_failure("startup transport native endpoints");
    int server = sockets[0], client = sockets[1];
    struct sockaddr_un client_address;
    bind_endpoint(server, &__dserver_socket_address_data, 's', mode);
    bind_endpoint(client, &client_address, 'c', mode);
    struct timeval timeout = {.tv_sec = 1};
    if (setsockopt(client, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)))
        setup_failure("startup transport receive deadline");
    __dserver_main_thread_socket_fd = client;

    dserver_rpc_reply_exec_startup_t reply = {0};
    reply.header.number = dserver_callnum_exec_startup;
    reply.body.plan_input = reply.body.plan_output = reply.body.plan_error = -1;
    static const char runtime_root[] = "/native-transport";
    if (mode != REFUSAL) {
        reply.body.contract_version = DSERVER_EXEC_STARTUP_CONTRACT_VERSION;
        reply.body.disposition = dserver_exec_startup_ordinary_restore;
        reply.body.runtime_root_length = sizeof(runtime_root) - 1;
        memcpy(reply.body.runtime_root, runtime_root, sizeof(runtime_root) - 1);
    } else {
        reply.header.code = -ESTALE;
    }
    int rights[2] = {source[0], source[1]};
    size_t right_count = 0;
    if (mode == ADMIT || mode == MALFORMED) {
        reply.body.standard_plan_kind = dserver_exec_standard_plan_preserve;
        reply.body.standard_plan_mask = 5;
        reply.body.plan_input = 0;
        reply.body.plan_error = mode == ADMIT ? 1 : 0;
        right_count = 2;
    }
    send_packet(server, &client_address, &reply, sizeof(reply), rights, right_count);

    uint32_t version = 0, disposition = 0, length = 0, kind = 0, mask = 0;
    uint8_t root[64] = {0};
    int plan[3] = {-1, -1, -1};
    uint32_t phase = mode == CONFIRM ? dserver_exec_startup_confirm : dserver_exec_startup_admit;
    int received_before = fd_count();
    int status = dserver_rpc_exec_startup(11, 29, source[0], source[1], source[0], -1, source[1],
        0, 0, 0, phase, sizeof(root), &version, &disposition, &length, root,
        &kind, &mask, &plan[0], &plan[1], &plan[2]);
    printf("startup transport case=%d status=%d\n", mode, status);
    if (mode == ADMIT || mode == CONFIRM) {
        check(status == 0, "generated startup accepts a canonical native reply");
        check(version == DSERVER_EXEC_STARTUP_CONTRACT_VERSION &&
            disposition == dserver_exec_startup_ordinary_restore &&
            length == sizeof(runtime_root) - 1 && !memcmp(root, runtime_root, length),
            "canonical contract and root are published");
        if (mode == ADMIT) {
            check(kind == dserver_exec_standard_plan_preserve && mask == 5 && plan[1] == -1,
                "Admit publishes the selected plan and closed slot");
            check(same_object(plan[0], source[0]) && same_object(plan[2], source[1]),
                "Admit returns the correct owned references by descriptor index");
            check(plan[0] >= 0 && plan[2] >= 0 &&
                fcntl(plan[0], F_GETFD) == FD_CLOEXEC && fcntl(plan[2], F_GETFD) == FD_CLOEXEC,
                "every returned plan right arrives close-on-exec");
            check(fcntl(source[0], F_GETFD) == 0 && fcntl(source[1], F_GETFD) == 0,
                "receiving close-on-exec does not change sender descriptor flags");
        } else {
            check(kind == dserver_exec_standard_plan_none && mask == 0 &&
                plan[0] == -1 && plan[1] == -1 && plan[2] == -1,
                "Confirm succeeds without plan rights");
        }
    } else {
        check(status == (mode == REFUSAL ? -ESTALE : -EBADMSG),
            "canonical refusal is preserved and malformed ownership is rejected");
        check(!version && !disposition && !length && !root[0] && !kind && !mask &&
            plan[0] == -1 && plan[1] == -1 && plan[2] == -1,
            "failed replies leave all caller outputs unpublished");
        check(fd_count() == received_before, "failed reply closes every received right");
    }
    check_request(server, phase);
    for (size_t i = 0; i < 3; ++i) if (plan[i] >= 0) close(plan[i]);
    close(source[0]); close(source[1]); close(client); close(server);
    __dserver_main_thread_socket_fd = -1;
    check(fd_count() == before, "case retires every transport and reference owner");
}

typedef long (*receive_hook)(int, struct msghdr*);

static void check_receive_hook(receive_hook hook, bool cloexec) {
    int before = fd_count(), sockets[2], pipefds[2];
    if (socketpair(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0, sockets) || pipe(pipefds)) abort();
    uint32_t payload = 0;
    send_packet(sockets[1], NULL, &payload, sizeof(payload), pipefds, 1);
    union { struct cmsghdr align; char bytes[CMSG_SPACE(sizeof(int))]; } control = {0};
    struct iovec vector = {&payload, sizeof(payload)};
    struct msghdr message = {0};
    message.msg_iov = &vector; message.msg_iovlen = 1;
    message.msg_control = control.bytes; message.msg_controllen = sizeof(control.bytes);
    check(hook(sockets[0], &message) == sizeof(payload), "native receive accepts ordinary message");
    struct cmsghdr* header = CMSG_FIRSTHDR(&message);
    if (!header || header->cmsg_level != SOL_SOCKET || header->cmsg_type != SCM_RIGHTS ||
        header->cmsg_len != CMSG_LEN(sizeof(int))) abort();
    int received;
    memcpy(&received, CMSG_DATA(header), sizeof(received));
    check(fcntl(received, F_GETFD) == (cloexec ? FD_CLOEXEC : 0),
        cloexec ? "new hook receives atomic close-on-exec rights" : "legacy receive flags stay unchanged");
    close(received);
    check(hook(-1, &message) == -EBADF, "native receive keeps negative errno translation");

    dserver_s2c_callhdr_t s2c = {0};
    s2c.call_number = DSERVER_S2C_CALL_NUMBER;
    send_packet(sockets[1], NULL, &s2c, sizeof(s2c), NULL, 0);
    fflush(NULL);
    pid_t child = fork();
    if (child < 0) abort();
    if (!child) {
        struct iovec incoming = {&s2c, sizeof(s2c)};
        struct msghdr rejected = {0};
        rejected.msg_iov = &incoming; rejected.msg_iovlen = 1;
        hook(sockets[0], &rejected);
        _exit(91);
    }
    int status;
    if (waitpid(child, &status, 0) != child) abort();
    check(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT,
        "native receive still rejects unexpected server-to-client calls");
    close(pipefds[0]); close(pipefds[1]); close(sockets[0]); close(sockets[1]);
    check(fd_count() == before, "receive-hook control retires every descriptor");
}

int main(void) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    struct rlimit no_core = {0, 0};
    if (setrlimit(RLIMIT_CORE, &no_core)) setup_failure("startup transport disable core dumps");
    for (int mode = ADMIT; mode <= MALFORMED; ++mode) run_reply_case(mode);
    check_receive_hook(dserver_rpc_hooks_receive_message, false);
#ifdef dserver_rpc_hooks_receive_message_cloexec
    check_receive_hook(dserver_rpc_hooks_receive_message_cloexec, true);
#else
    check(false, "production loader declares its atomic close-on-exec receive hook");
#endif
    printf("mldr startup transport checks=%d failures=%d\n", checks, failures);
    return failures ? 1 : 0;
}
