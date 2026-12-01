/*
 * Ordinary Mach IPC contract. Reuses Darling's message helpers without their
 * queue-mapping introspection or environment switch. See the standalone
 * tools/upstream-sudo/ordinary-ipc project for provenance and coverage limits.
 */
#include "mach_sq_common.h"

#include <bsm/libbsm.h>
#include <errno.h>
#include <sys/wait.h>

static volatile sig_atomic_t child_pid = -1;

static void stop_child(void)
{
    if (child_pid > 0) {
        kill(child_pid, SIGKILL);
        while (waitpid(child_pid, NULL, 0) < 0 && errno == EINTR) {}
        child_pid = -1;
    }
}

static void timed_out(int sig)
{
    (void)sig;
    if (child_pid > 0)
        kill(child_pid, SIGKILL);
    static const char message[] = "FAIL: Mach IPC watchdog\n";
    write(STDERR_FILENO, message, sizeof(message) - 1);
    _exit(1);
}

static void receive_checked(mach_port_t port, mach_msg_size_t size,
    mach_msg_id_t id, mach_port_seqno_t seqno, pid_t sender)
{
    sq_buffer_t buffer;
    memset(&buffer, 0xa5, sizeof(buffer));
    mach_msg_return_t result = sq_receive_ex(port, &buffer, sizeof(buffer),
        MACH_RCV_TIMEOUT | MACH_RCV_TRAILER_TYPE(MACH_MSG_TRAILER_FORMAT_0) |
        MACH_RCV_TRAILER_ELEMENTS(MACH_RCV_TRAILER_AUDIT), 2000);
    SQ_KR(result, "receive");
    SQ_CHECK(buffer.header.msgh_size == size && buffer.header.msgh_id == id,
        "message size or identifier changed");
    SQ_CHECK(buffer.header.msgh_local_port == port &&
        buffer.header.msgh_remote_port == MACH_PORT_NULL &&
        !(buffer.header.msgh_bits & MACH_MSGH_BITS_COMPLEX), "received header");
    for (mach_msg_size_t i = 0; i < size - sizeof(buffer.header); ++i)
        SQ_CHECK(buffer.body[i] == (uint8_t)(id * 7 + i), "payload byte %u", i);

    mach_msg_audit_trailer_t trailer;
    SQ_CHECK(size + sizeof(trailer) <= sizeof(buffer), "trailer buffer bounds");
    memcpy(&trailer, (const uint8_t *)&buffer + size, sizeof(trailer));
    SQ_CHECK(trailer.msgh_trailer_type == MACH_MSG_TRAILER_FORMAT_0 &&
        trailer.msgh_trailer_size == sizeof(trailer), "audit trailer layout");
    SQ_CHECK(trailer.msgh_seqno == seqno, "sequence %u, expected %u",
        trailer.msgh_seqno, seqno);
    SQ_CHECK(audit_token_to_pid(trailer.msgh_audit) == sender, "sender PID");
    SQ_CHECK(audit_token_to_euid(trailer.msgh_audit) == geteuid() &&
        audit_token_to_ruid(trailer.msgh_audit) == getuid(), "sender user IDs");
    SQ_CHECK(audit_token_to_egid(trailer.msgh_audit) == getegid() &&
        audit_token_to_rgid(trailer.msgh_audit) == getgid(), "sender group IDs");

    /* The child retains our IDs; compare the opaque security token through
     * the public task-info API instead of interpreting its representation. */
    security_token_t security;
    mach_msg_type_number_t count = TASK_SECURITY_TOKEN_COUNT;
    kern_return_t kr = task_info(mach_task_self(), TASK_SECURITY_TOKEN,
        (task_info_t)&security, &count);
    SQ_KR(kr, "task security token");
    SQ_CHECK(count == TASK_SECURITY_TOKEN_COUNT &&
        memcmp(&security, &trailer.msgh_sender, sizeof(security)) == 0,
        "sender security token");
}

static void payload_and_timeouts(void)
{
    static const mach_msg_size_t sizes[] = { sizeof(mach_msg_header_t) + 8, 236, 300 };
    mach_port_t port = sq_port(true);
    mach_port_seqno_t seqno = 0;
    for (unsigned i = 0; i < sizeof(sizes) / sizeof(sizes[0]); ++i) {
        for (int make = 0; make < 2; ++make) {
            mach_msg_id_t id = 100 + (mach_msg_id_t)seqno;
            mach_msg_return_t result = sq_send_ex(port,
                make ? MACH_MSG_TYPE_MAKE_SEND : MACH_MSG_TYPE_COPY_SEND,
                sizes[i], id, MACH_SEND_TIMEOUT, 2000);
            SQ_KR(result, "send");
            receive_checked(port, sizes[i], id, seqno++, getpid());
        }
    }

    natural_t short_token[TASK_SECURITY_TOKEN_COUNT + 1];
    for (unsigned i = 0; i < sizeof(short_token) / sizeof(short_token[0]); ++i)
        short_token[i] = 0xcafef00d;
    mach_msg_type_number_t short_count = TASK_SECURITY_TOKEN_COUNT - 1;
    kern_return_t kr = task_info(mach_task_self(), TASK_SECURITY_TOKEN,
        (task_info_t)short_token, &short_count);
    printf("task security short buffer: kr=0x%x returned-count=%u\n", kr, short_count);
    SQ_CHECK(kr != KERN_SUCCESS, "undersized security-token buffer accepted");
    /* The count limits the writable capacity. The public manual does not
     * promise that the in/out count or in-capacity bytes survive an error. */
    for (unsigned i = TASK_SECURITY_TOKEN_COUNT - 1;
        i < sizeof(short_token) / sizeof(short_token[0]); ++i)
        SQ_CHECK(short_token[i] == 0xcafef00d, "security token exceeded buffer capacity");

    sq_buffer_t buffer;
    SQ_CHECK(sq_receive_ex(port, &buffer, sizeof(buffer), MACH_RCV_TIMEOUT, 0) ==
        MACH_RCV_TIMED_OUT, "empty receive poll");
    SQ_CHECK(sq_receive_ex(port, &buffer, sizeof(buffer), MACH_RCV_TIMEOUT, 20) ==
        MACH_RCV_TIMED_OUT, "empty receive timeout");
    sq_set_qlimit(port, 1);
    mach_msg_return_t result = sq_send_ex(port, MACH_MSG_TYPE_COPY_SEND, 32,
        200, MACH_SEND_TIMEOUT, 2000);
    SQ_KR(result, "fill queue");
    SQ_CHECK(sq_send_ex(port, MACH_MSG_TYPE_COPY_SEND, 32, 201,
        MACH_SEND_TIMEOUT, 20) == MACH_SEND_TIMED_OUT, "full send timeout");
    receive_checked(port, 32, 200, seqno, getpid());
    SQ_CHECK(sq_receive_ex(port, &buffer, sizeof(buffer), MACH_RCV_TIMEOUT, 0) ==
        MACH_RCV_TIMED_OUT, "timed-out send must not enqueue a message");
    sq_destroy(port);
    puts("PASS: Mach IPC payload, trailers and timeouts");
}

static void cross_process(void)
{
    mach_port_t port = sq_port(true), original;
    kern_return_t kr = task_get_special_port(mach_task_self(), TASK_BOOTSTRAP_PORT, &original);
    SQ_KR(kr, "get bootstrap");
    kr = task_set_special_port(mach_task_self(), TASK_BOOTSTRAP_PORT, port);
    SQ_KR(kr, "set bootstrap");
    /* As in the existing stopped-receiver fixture, the special port transfers
     * a send right to the child without assuming ordinary rights survive fork. */
    child_pid = fork();
    SQ_CHECK(child_pid >= 0, "fork");
    if (child_pid == 0) {
        alarm(10);
        mach_port_t destination;
        kr = task_get_special_port(mach_task_self(), TASK_BOOTSTRAP_PORT, &destination);
        SQ_KR(kr, "child bootstrap");
        mach_msg_return_t result = sq_send_ex(destination, MACH_MSG_TYPE_COPY_SEND,
            236, 900, MACH_SEND_TIMEOUT, 2000);
        SQ_KR(result, "child send");
        _exit(0);
    }
    kr = task_set_special_port(mach_task_self(), TASK_BOOTSTRAP_PORT, original);
    SQ_KR(kr, "restore bootstrap");
    receive_checked(port, 236, 900, 0, child_pid);
    int status;
    pid_t waited;
    do { waited = waitpid(child_pid, &status, 0); } while (waited < 0 && errno == EINTR);
    SQ_CHECK(waited == child_pid, "waitpid");
    child_pid = -1;
    SQ_CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0, "child status %d", status);
    mach_port_deallocate(mach_task_self(), original);
    sq_destroy(port);
    puts("PASS: Mach IPC cross-process payload and trailers");
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    SQ_CHECK(argc == 2, "expected payload or fork case");
    SQ_CHECK(getenv("DARLING_MACH_SERVER") == NULL, "IPC override must be absent");
    SQ_CHECK(getuid() != 0 && getuid() == geteuid() && getgid() == getegid(),
        "run as an ordinary user without set-ID privileges");
    atexit(stop_child);
    signal(SIGALRM, timed_out);
    alarm(20);
    if (strcmp(argv[1], "payload") == 0)
        payload_and_timeouts();
    else if (strcmp(argv[1], "fork") == 0)
        cross_process();
    else
        SQ_CHECK(false, "unknown case: %s", argv[1]);
    alarm(0);
    return 0;
}
