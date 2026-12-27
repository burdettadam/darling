/* SPDX-License-Identifier: GPL-3.0-or-later */
// Actual loader control flow and stack building; no synthetic credential model.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <setjmp.h>
#include <ucontext.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/personality.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
#pragma GCC diagnostic push
// The existing generated call-name helper is not used by these loader bodies.
#pragma GCC diagnostic ignored "-Wattributes"
#pragma GCC diagnostic ignored "-Wunused-function"
#include <darlingserver/rpc.h>
#pragma GCC diagnostic pop
#include <darlingserver/exec-transition.h>
#include "loader.h"
#include "interpreter_path.h"
#include "elfcalls/elfcalls.h"
#if MLDR_HAS_EXTERNAL_EMULATOR
#include "emu/emu_external.h"
#include "exec_target.h"
#define MLDR_SELF_CPU_TYPE CPU_TYPE_X86_64
#define CPU_ARCH_ABI64 0x01000000
#endif

#define PAGE_SIZE 4096UL
#define LAYOUT_RETRY_ENV "__mldr_layout_retry"
#define LAYOUT_RETRY_MAX 8
#ifndef CPU_TYPE_X86
#define CPU_TYPE_X86 7
#endif

static unsigned checks, failures;
#define CHECK(condition, label) do { ++checks; if (!(condition)) { ++failures; \
    printf("FAIL: %s\n", label); } else printf("PASS: %s\n", label); } while (0)
static void require(bool condition, const char* label) {
    if (!condition) { fprintf(stderr, "BLOCKED: %s (errno=%d)\n", label, errno); exit(2); }
}

static struct load_results mldr_load_results;
static struct sockaddr_un __dserver_socket_address_data;
static int __dserver_main_thread_socket_fd, __dserver_process_lifetime_pipe_fd;
static void* __mldr_main_stack_top;
static const char* exec_path;
#if MLDR_HAS_EXTERNAL_EMULATOR
static uint32_t external_guest_cputype;
static bool exec_path_explicit;
#endif
static unsigned int inherited_nofile[2];
static bool have_inherited_nofile;
static int socket_bitmap;
static char** original_environ;

static jmp_buf outcome;
static char events[128];
#if MLDR_HAS_PTRAUTH_RESULT
// Upstream reports PAC state before constructing the apple vector. Keep the
// complete ordered path checked for both that ABI and older source controls.
#define IMAGE_SETUP_EVENTS "ASDNUP"
#define INITIAL_LAUNCH_EVENTS "LKVRQIASDNUPG"
#define MANAGED_LAUNCH_EVENTS "LVBRQIASDNUPCG"
#else
#define IMAGE_SETUP_EVENTS "DNUAP"
#define INITIAL_LAUNCH_EVENTS "LKVRQISDNUAPG"
#define MANAGED_LAUNCH_EVENTS "LVBRQISDNUAPCG"
#endif
static size_t event_count;
static unsigned legacy_calls, begin_calls, complete_calls, lifetime_creations, close_calls;
static uint32_t advertised_version;
static int version_error, legacy_error, begin_error, complete_error, fail_stage;
static bool pidfd_kernel, mapping_conflict, arguments_ok, image_loaded, stack_ready;
static bool guest_started, guest_carrier, native_carrier, original_carrier, ordinary_env_preserved;
static bool retry_carrier, retry_image, real_retry;
static int retry_pipe, retry_calls, exited, expected_lifetime, expected_image_fd;
static uint64_t expected_process, expected_attempt;
static unsigned char stack_storage[256 * 1024];
static char argument_storage[256], environment_storage[2048];
static char* arguments[4];
static char* test_environment[16];
static char** original_environment = test_environment;
static char* native_environment[16];
static size_t environment_used, environment_count;

static void event(char value) {
    if (event_count + 1 >= sizeof(events)) abort();
    events[event_count++] = value;
    events[event_count] = 0;
}
static _Noreturn void controlled_exit(int value) { exited = value; longjmp(outcome, 1); }
#if !MLDR_HAS_EXTERNAL_EMULATOR
static _Noreturn void controlled_abort(void) { controlled_exit(134); }
#endif

static bool contains_carrier(char* const* values) {
    for (size_t i = 0; values && values[i]; ++i)
        if (dserver_exec_transition_is_env(values[i]) || dserver_exec_image_is_env(values[i])) return true;
    return false;
}

int dserver_rpc_checkin(bool forked, int32_t parent, void* stack, int reader) {
    event('K'); ++legacy_calls;
    arguments_ok &= !forked && parent == 0 && stack != NULL && reader == expected_lifetime;
    return legacy_error;
}
int dserver_rpc_mldr_path(char* buffer, uint64_t size, uint64_t* length, uint32_t* version) {
    event('V');
    arguments_ok &= !buffer && size == 0 && length && version && *version == 0;
    if (version_error) return version_error;
    *length = 17; *version = advertised_version;
    return 0;
}
int dserver_rpc_exec_checkin(uint64_t process, uint64_t attempt, void* stack, int image_fd) {
    event('B'); ++begin_calls;
    arguments_ok &= process == expected_process && attempt == expected_attempt && stack != NULL && image_fd == expected_image_fd;
    return begin_error;
}
int dserver_rpc_exec_complete(uint64_t process, uint64_t attempt) {
    event('C'); ++complete_calls;
    arguments_ok &= process == expected_process && attempt == expected_attempt && image_loaded && stack_ready &&
        strstr(events, IMAGE_SETUP_EVENTS) != NULL;
    return complete_error;
}
static const char* test_root;
int dserver_rpc_vchroot_path(char* buffer, uint64_t capacity, uint64_t* length) {
    event('R'); arguments_ok &= buffer && capacity == 4096 && length;
    *length = test_root ? strlen(test_root) : 0;
    if (*length >= capacity) return -ENAMETOOLONG;
    if (*length) memcpy(buffer, test_root, *length + 1);
    return 0;
}
int dserver_rpc_set_dyld_info(uint64_t address, uint64_t length) {
    (void)address; (void)length; event('D'); return fail_stage == 3 ? -EIO : 0;
}
int dserver_rpc_set_executable_path(const char* path, uint64_t size) {
    event('N'); arguments_ok &= path && size == strlen(path); return fail_stage == 4 ? -EIO : 0;
}
int dserver_rpc_set_executable_uuid(const void* uuid) {
    event('U'); arguments_ok &= uuid != NULL; return fail_stage == 5 ? -EIO : 0;
}
int dserver_rpc_set_executable_platform(uint32_t platform) {
    event('P'); arguments_ok &= platform == 1; return 0;
}

static int controlled_prctl(int option, ...) { (void)option; return 0; }
static int controlled_personality(unsigned long value) { (void)value; return 0; }
static int controlled_close(int fd) { if (fd >= 0) ++close_calls; return 0; }
static int __mldr_create_rpc_socket(void) { return 101; }
static void __mldr_close_rpc_socket(int fd) { controlled_close(fd); }
static bool is_kernel_at_least(int major, int minor) { require(major == 5 && minor == 3, "known lifetime predicate"); return pidfd_kernel; }
static int __mldr_create_process_lifetime_pipe(int* fds) {
    bool use_pidfd = is_kernel_at_least(5, 3);
    if (!use_pidfd) ++lifetime_creations;
    fds[0] = use_pidfd ? -1 : 31;
    fds[1] = use_pidfd ? -1 : 32;
    return 0;
}
static void __mldr_close_process_lifetime_pipe(int fd) { controlled_close(fd); }
static int socket_bitmap_place(int* bitmap, int fd) { (void)bitmap; return fd + 100; }
static unsigned long commpage_address(bool wide) { (void)wide; return (unsigned long)(stack_storage + sizeof(stack_storage)); }
static unsigned long commpage_length(bool wide) { (void)wide; return PAGE_SIZE; }
#if MLDR_HAS_EXTERNAL_EMULATOR
static void commpage_setup_arch(bool wide, bool emulated) { (void)wide; (void)emulated; }
static unsigned long commpage_address_arch(bool wide, bool emulated) { (void)emulated; return commpage_address(wide); }
#else
static void commpage_setup(bool wide) { (void)wide; }
#endif
static void mldr_apply_exec_policy(struct load_results* lr, bool narrow, uint32_t flags) { (void)lr; (void)narrow; (void)flags; }
static void* compatible_mmap(void* address, size_t length, int prot, int flags, int fd, off_t offset) {
    (void)length; (void)flags; (void)fd; (void)offset;
    if (prot == PROT_NONE && mapping_conflict) { errno = EEXIST; return MAP_FAILED; }
    return address;
}
static int controlled_munmap(void* address, size_t length) { (void)address; (void)length; return 0; }
#if MLDR_HAS_STARTUP_PROTOCOL
/* These existing controls cover ordinary startup only. Preserve its no-op
 * admission and keep selected startup closed instead of synthesizing a grant. */
static int admit_selected_startup(struct load_results* lr) {
    return lr->exec_path_is_guest ? -EOPNOTSUPP : 0;
}
#endif
static ssize_t controlled_readlink(const char* path, char* buffer, size_t size) {
    if (real_retry) return readlink(path, buffer, size);
    const char name[] = "/private/control-mldr";
    require(size >= sizeof(name), "readlink control capacity");
    memcpy(buffer, name, sizeof(name) - 1);
    return sizeof(name) - 1;
}
static int controlled_execv(const char* path, char* const argv[]) {
    dserver_exec_transition_t transition;
    bool present = false;
    ++retry_calls;
    retry_carrier = dserver_exec_transition_from_env((const char* const*)environ, &transition, &present) && present &&
        transition.process_identity == expected_process && transition.attempt == expected_attempt;
    int image_fd = -1;
    retry_image = dserver_exec_image_from_env((const char* const*)environ, &image_fd, &present) &&
        (expected_image_fd < 0 ? !present : present && image_fd == expected_image_fd);
    if (real_retry) {
        char bytes[4];
        if (!retry_carrier || !retry_image || pread(image_fd, bytes, sizeof(bytes), 0) != sizeof(bytes) ||
            memcmp(bytes, "held", sizeof(bytes)) || write(retry_pipe, "H", 1) != 1) _exit(3);
        return execv(path, argv);
    }
    if (strstr(path, "mldr32")) longjmp(outcome, 3);
    errno = ENOENT;
    return -1;
}

#define exit controlled_exit
#define abort controlled_abort
#include "environment.inc"
#define munmap controlled_munmap
#define readlink controlled_readlink
#define execv controlled_execv
#define personality controlled_personality
#include "retry.inc"
#undef personality
#undef execv
#undef readlink
#undef munmap
#define close controlled_close
#if !MLDR_HAS_IMAGE_PROTOCOL
#define dserver_rpc_exec_checkin(process, attempt, stack) dserver_rpc_exec_checkin(process, attempt, stack, -1)
#endif
#if MLDR_HAS_EXEC_GUARD
#include "exec_guard.h"
static struct mldr_exec_guard exec_guard;
#endif
#include "registration.inc"
#if !MLDR_HAS_IMAGE_PROTOCOL
#undef dserver_rpc_exec_checkin
#endif
#undef close
#undef abort
#undef exit

void elfcalls_make(struct elf_calls* calls) {
    event('S');
    if (fail_stage == 2) controlled_exit(1);
    memset(calls, 0, sizeof(*calls));
    stack_ready = true;
}
#if defined(__aarch64__)
uintptr_t __darling_arm64_tsd_slot_offset(void) { return 0; }
bool __darling_arm64_rseq_cpu_offset(intptr_t* offset) { (void)offset; return false; }
#endif
#define GEN_64BIT
#define exit controlled_exit
#pragma GCC diagnostic push
// Existing stack.c uses signed loop indices and retains an unused local.
#pragma GCC diagnostic ignored "-Wsign-compare"
#pragma GCC diagnostic ignored "-Wunused-variable"
#include "stack.c"
#pragma GCC diagnostic pop
#undef exit
#undef GEN_64BIT
static void setup_stack32(const char* path, struct load_results* lr) { (void)path; (void)lr; controlled_exit(2); }

static void load(const char* path, int architecture, bool dylinker, char** argv, struct load_results* lr) {
    (void)path; (void)architecture; (void)dylinker; (void)argv;
    event('L');
    lr->platform = 1;
    if (fail_stage == 6) controlled_exit(1);
    setup_space(lr, true);
    event('Q'); // The unchanged image-load/code-signing boundary is controlled.
    if (fail_stage == 1) controlled_exit(1);
    image_loaded = true;
    event('I');
}
#if MLDR_HAS_PTRAUTH_RESULT
static bool maybe_disable_ptrauth(bool arm64e) {
    arguments_ok &= arm64e == mldr_load_results.arm64e && !stack_ready;
    event('A');
    return false;
}
#else
static void maybe_disable_ptrauth(void) { event('A'); }
#endif
static _Noreturn void start_thread(struct load_results* lr) {
    event('G'); guest_started = true;
    unsigned long* words = (unsigned long*)lr->stack_top;
    size_t argc = words[1];
    char** environment = (char**)&words[2 + argc + 1];
    guest_carrier = contains_carrier(environment);
    native_carrier = contains_carrier(environ);
    original_carrier = contains_carrier(original_environment);
    const char* first = getenv("KEEP_ONE");
    const char* second = getenv("KEEP_TWO");
    ordinary_env_preserved = first && second && !strcmp(first, "first") && !strcmp(second, "second");
    longjmp(outcome, 2);
}

#define main actual_loader_main
#define exit controlled_exit
#define abort controlled_abort
#define prctl controlled_prctl
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-variable"
#include "main.inc"
#pragma GCC diagnostic pop
#undef prctl
#undef abort
#undef exit
#undef main

// Actual native thread teardown body: stand-ins preserve its exit route,
// while the real generated declarations check the appended Checkout outputs.
#if MLDR_HOST_CONTEXT
static __thread ucontext_t* volatile t_host_context;
#else
static __thread jmp_buf t_jmpbuf;
#endif
static __thread int t_server_socket = -1;
static __thread void* t_freeaddr;
static __thread size_t t_freesize;
static unsigned checkout_calls, explicit_checkout_calls;
static int checkout_error;
int dserver_rpc_checkout(int fd, bool macho, int image_fd, uint64_t* attempt, uint64_t* process) {
    ++checkout_calls; arguments_ok &= fd == -1 && !macho && image_fd == -1 && !attempt && !process; return checkout_error;
}
int dserver_rpc_explicit_checkout(int socket, int fd, bool macho, int image_fd, uint64_t* attempt, uint64_t* process) {
    ++explicit_checkout_calls;
    arguments_ok &= socket == t_server_socket && fd == -1 && !macho && image_fd == -1 && !attempt && !process;
    return checkout_error;
}
int dserver_rpc_kprintf(const char* text, uint64_t size) { (void)text; (void)size; return 0; }
int dserver_rpc_explicit_kprintf(int socket, const char* text, uint64_t size) { (void)socket; (void)text; (void)size; return 0; }
static int controlled_sigmask(int how, const sigset_t* set, sigset_t* previous) { (void)how; (void)set; (void)previous; return 0; }
static long controlled_syscall(long number) { require(number == SYS_gettid, "thread teardown syscall"); return getpid() + 1; }
#define pthread_sigmask controlled_sigmask
#define syscall controlled_syscall
#if !MLDR_HAS_PROTOCOL
// Signature-only baseline adaptation: the old teardown body supplies no outputs.
#define dserver_rpc_checkout(fd, macho) dserver_rpc_checkout(fd, macho, -1, NULL, NULL)
#define dserver_rpc_explicit_checkout(socket, fd, macho) dserver_rpc_explicit_checkout(socket, fd, macho, -1, NULL, NULL)
#elif !MLDR_HAS_IMAGE_PROTOCOL
#define dserver_rpc_checkout(fd, macho, attempt, process) dserver_rpc_checkout(fd, macho, -1, attempt, process)
#define dserver_rpc_explicit_checkout(socket, fd, macho, attempt, process) dserver_rpc_explicit_checkout(socket, fd, macho, -1, attempt, process)
#endif
#pragma GCC diagnostic push
// The production teardown signature currently leaves pthobj_size unused.
#pragma GCC diagnostic ignored "-Wunused-parameter"
#include "termination.inc"
#pragma GCC diagnostic pop
#if !MLDR_HAS_IMAGE_PROTOCOL
#undef dserver_rpc_checkout
#undef dserver_rpc_explicit_checkout
#endif
#undef syscall
#undef pthread_sigmask

static void add_environment(const char* text) {
    size_t length = strlen(text) + 1;
    require(environment_count + 1 < 16 && environment_used + length <= sizeof(environment_storage), "bounded test environment");
    char* value = environment_storage + environment_used;
    memcpy(value, text, length); environment_used += length;
    original_environment[environment_count++] = value;
    original_environment[environment_count] = NULL;
}
static void reset(const char* carrier, bool separate) {
    test_root = NULL;
    memset(&mldr_load_results, 0, sizeof(mldr_load_results));
    memset(&__dserver_socket_address_data, 0, sizeof(__dserver_socket_address_data));
    memset(stack_storage, 0, sizeof(stack_storage));
    event_count = 0; events[0] = 0;
    legacy_calls = begin_calls = complete_calls = lifetime_creations = close_calls = 0;
    advertised_version = DSERVER_EXEC_PROTOCOL_VERSION;
    version_error = legacy_error = begin_error = complete_error = fail_stage = exited = retry_calls = 0;
    arguments_ok = pidfd_kernel = true;
    mapping_conflict = image_loaded = stack_ready = guest_started = false;
    guest_carrier = native_carrier = original_carrier = ordinary_env_preserved = false;
    retry_carrier = retry_image = real_retry = false;
#if MLDR_HAS_EXTERNAL_EMULATOR
    external_guest_cputype = 0; exec_path_explicit = false;
#endif
    expected_process = 99; expected_attempt = 7; expected_lifetime = -1; expected_image_fd = -1;
    original_environment = test_environment;
    environment_used = environment_count = 0;
    add_environment("KEEP_ONE=first");
    add_environment("__mldr_sockpath=/private/controlled.sock");
    add_environment("KEEP_TWO=second");
    if (carrier) add_environment(carrier);
    memcpy(native_environment, original_environment, sizeof(native_environment));
    environ = separate ? native_environment : original_environment;
    const char first[] = "mldr!/guest/control";
    const char second[] = "guest-argv0";
    memcpy(argument_storage, first, sizeof(first));
    memcpy(argument_storage + sizeof(first), second, sizeof(second));
    arguments[0] = argument_storage; arguments[1] = argument_storage + sizeof(first); arguments[2] = NULL;
}
static void invoke_loader(int argc, char** argv) {
#if MLDR_HAS_EXEC_GUARD
    uint64_t saved;
    require(!mldr_exec_mask(SIG_SETMASK, NULL, &saved), "capture fixture signal mask");
    exec_guard = (struct mldr_exec_guard){0};
#endif
    if (setjmp(outcome) == 0) {
        (void)actual_loader_main(argc, argv, original_environment);
        require(false, "loader must transfer control or terminate");
    }
#if MLDR_HAS_EXEC_GUARD
    require(!mldr_exec_mask(SIG_SETMASK, &saved, NULL), "restore mask after simulated loader exit");
#endif
}
static void invoke(void) {
    invoke_loader(2, arguments);
}

static void registration_controls(void) {
#if MLDR_HAS_PROTOCOL
    int stack;
    struct load_results lr = {0};
    reset(NULL, false); expected_lifetime = 31;
    CHECK(checkin_process(&lr, &stack, 31) == 0 && !strcmp(events, "KV") && arguments_ok,
          "initial registration sends its lifetime reader before version negotiation");
    reset(NULL, false); legacy_error = -EIO;
    CHECK(checkin_process(&lr, &stack, -1) == -EIO && !strcmp(events, "K"),
          "initial check-in failure stops before version negotiation");
    reset(NULL, false); advertised_version = 0;
    CHECK(checkin_process(&lr, &stack, -1) == -EPROTONOSUPPORT && !strcmp(events, "KV"),
          "initial registration rejects an unmatched server version");
    lr.has_exec_transition = true; lr.exec_transition = (dserver_exec_transition_t){99, 7};
    reset(NULL, false);
    CHECK(checkin_process(&lr, &stack, -1) == 0 && !strcmp(events, "VB") && arguments_ok,
          "managed check-in negotiates before sending the exact operation tuple");
#if MLDR_HAS_EXTERNAL_EMULATOR
    bool* emulated[] = {&lr.emulated_x86_64, &lr.emulated_arm64, &lr.emulated_i386, &lr.emulated_ppc};
    for (size_t i = 0; i < sizeof(emulated) / sizeof(*emulated); ++i) {
        reset(NULL, false); *emulated[i] = true;
        CHECK(checkin_process(&lr, &stack, -1) == -ENOTSUP && !events[0] && !legacy_calls && !begin_calls,
              "emulated managed replacement refuses before any registration RPC");
        *emulated[i] = false;
    }
#endif
    reset(NULL, false); advertised_version = DSERVER_EXEC_PROTOCOL_VERSION + 1;
    CHECK(checkin_process(&lr, &stack, -1) == -EPROTONOSUPPORT && !strcmp(events, "V") && !legacy_calls && !begin_calls,
          "managed version mismatch sends no new call and has no legacy fallback");
    reset(NULL, false); advertised_version = DSERVER_EXEC_PROTOCOL_VERSION - 1;
    CHECK(checkin_process(&lr, &stack, -1) == -EPROTONOSUPPORT && !strcmp(events, "V") && !legacy_calls && !begin_calls,
          "the immediately previous runtime refuses before replacement registration");
    reset(NULL, false); version_error = -EPROTO;
    CHECK(checkin_process(&lr, &stack, -1) == -EPROTO && !strcmp(events, "V"),
          "known-RPC transport failure is preserved without a new call");
    reset(NULL, false); begin_error = -ESTALE;
    CHECK(checkin_process(&lr, &stack, -1) == -ESTALE && !strcmp(events, "VB") && !legacy_calls,
          "managed begin rejection preserves the error and never falls back");
#if MLDR_HAS_STARTUP_PROTOCOL
    reset(NULL, false);
    lr = (struct load_results){.has_exec_transition = true, .exec_path_is_guest = true,
        .exec_transition = {99, 7}, .lifetime_pipe = -1};
    if (setjmp(outcome) == 0) setup_space(&lr, true);
    CHECK(exited == 1 && begin_calls == 1 && !complete_calls && !guest_started,
          "a returning selected-admission error terminates actual loader setup before completion or guest entry");
#endif
#endif
}

static void interpreter_case(const char* root, const char* path, const char* expected) {
    reset(NULL, false);
    test_root = root;
    char storage[256] = "mldr";
    require(strlen(path) < sizeof(storage) - sizeof("mldr") - sizeof("two words"),
            "bounded interpreter arguments");
    char* interpreter = storage + sizeof("mldr");
    char* arg = interpreter + strlen(path) + 1;
    strcpy(interpreter, path);
    strcpy(arg, "two words");
    char* vector[] = {storage, interpreter, arg, NULL};
    invoke_loader(3, vector);
    require(guest_started && arguments_ok && !strcmp(events, INITIAL_LAUNCH_EVENTS),
            "interpreter reaches the guest stack");
    unsigned long* words = (unsigned long*)mldr_load_results.stack_top;
    char** guest = (char**)&words[2];
    char** apple = guest + 3 + mldr_load_results.envc + 1;
    const char key[] = "executable_path=";
    CHECK(words[1] == 2 && guest[0] && !strcmp(guest[0], expected) &&
          guest[1] && !strcmp(guest[1], "two words") && !guest[2] &&
          guest[3] && !strcmp(guest[3], "KEEP_ONE=first"),
          "interpreter argv uses the guest spelling and preserves the argument tail");
    CHECK(apple[0] && !strncmp(apple[0], key, sizeof(key) - 1) &&
          !strcmp(apple[0] + sizeof(key) - 1, expected),
          "interpreter executable metadata uses the guest spelling");
}

static void startup_controls(void) {
    interpreter_case("/runtime", "/runtime/bin/sh", "/bin/sh");
    interpreter_case("/runtime/", "/runtime/bin/sh", "/bin/sh");
    interpreter_case("/runtime", "/runtime-tools/bin/sh", SYSTEM_ROOT "/runtime-tools/bin/sh");
    interpreter_case("/", "/bin/sh", "/bin/sh");
    const char* token = "__mldr_exec=6:99:7";
    reset(NULL, false); invoke();
    CHECK(guest_started && !strcmp(events, INITIAL_LAUNCH_EVENTS) && !complete_calls && arguments_ok,
          "initial launch keeps legacy registration and never completes an exec attempt");
    reset(NULL, false);
    static const char cleared[sizeof(argument_storage)];
    size_t prefix = strlen(arguments[0]) + 1;
    arguments[1] = NULL;
    invoke_loader(1, arguments);
    unsigned long* empty = (unsigned long*)mldr_load_results.stack_top;
    CHECK(guest_started && arguments_ok && !strcmp(events, INITIAL_LAUNCH_EVENTS) &&
          mldr_load_results.argc == 0 && !arguments[0] && ordinary_env_preserved &&
          !memcmp(argument_storage, cleared, prefix) && empty && !empty[1] && !empty[2] &&
          empty[3] && !strcmp((char*)empty[3], "KEEP_ONE=first"),
          "a target in the loader name can have a terminated empty guest argument vector");
    reset(token, false); invoke();
    CHECK(guest_started && !strcmp(events, MANAGED_LAUNCH_EVENTS) && complete_calls == 1 && !legacy_calls && arguments_ok,
          "managed completion follows loading, real stack construction and per-image metadata");
    CHECK(!guest_carrier && !native_carrier && !original_carrier && ordinary_env_preserved,
          "carrier is absent from native and original environments and the actual guest stack");
    CHECK(!lifetime_creations && __dserver_process_lifetime_pipe_fd == -1,
          "managed pidfd lifetime requires no inherited pipe or replacement pipe");
    reset(token, true); invoke();
    CHECK(guest_started && !guest_carrier && !native_carrier && !original_carrier && ordinary_env_preserved,
          "separate native environ preserves ordinary strings while removing a final carrier");
    reset("__mldr_exec=6:99:7", true);
    add_environment("TAIL=preserved");
    memcpy(native_environment, original_environment, sizeof(native_environment));
    invoke();
    CHECK(guest_started && !guest_carrier && !original_carrier && ordinary_env_preserved &&
          getenv("TAIL") && !strcmp(getenv("TAIL"), "preserved"),
          "middle carrier removal preserves subsequent native environment addresses");
    reset(NULL, false); pidfd_kernel = false; expected_lifetime = 31; invoke();
    CHECK(guest_started && lifetime_creations == 1 && arguments_ok && strstr(events, "KV"),
          "legacy-kernel initial launch delivers its created lifetime reader first");
    reset(token, false); pidfd_kernel = false; invoke();
    CHECK(!guest_started && !legacy_calls && !begin_calls && !complete_calls && !lifetime_creations,
          "managed legacy-kernel launch rejects a missing writer without inventing a lifetime");
    reset(token, false); pidfd_kernel = false;
    add_environment("__mldr_lifetime_pipe=41"); environ = original_environment; invoke();
    CHECK(guest_started && !lifetime_creations && __dserver_process_lifetime_pipe_fd == 141 && arguments_ok,
          "managed legacy-kernel launch preserves its inherited writer through placement");
    reset(token, false); complete_error = -ESTALE; invoke();
    CHECK(!guest_started && complete_calls == 1 && image_loaded && stack_ready && exited == 1,
          "completion rejection terminates the replacement before guest code");
    for (int stage = 1; stage <= 6; ++stage) {
        reset(token, false); fail_stage = stage; invoke();
        CHECK(!guest_started && !complete_calls && exited == 1,
              "load, stack or image-metadata failure cannot complete or enter guest code");
    }
    reset(token, false); begin_error = -ESTALE; invoke();
    CHECK(!guest_started && begin_calls == 1 && !legacy_calls && !complete_calls && exited == 1,
          "managed check-in rejection cannot enter loading completion or guest code");
    reset(token, false); advertised_version = 0; invoke();
    CHECK(!guest_started && !begin_calls && !legacy_calls && !complete_calls && exited == 1,
          "unmatched protocol cannot send new exec calls or run the managed image");
    reset(token, false); version_error = -EIO; invoke();
    CHECK(!guest_started && !begin_calls && !legacy_calls && !complete_calls && exited == 1,
          "version-query failure has no managed fallback");
    const char* bad[] = {"__mldr_exec=", "__mldr_exec=6:0:7", "__mldr_exec=6:99:0", "__mldr_exec=1:99:7", "__mldr_exec=2:99:7", "__mldr_exec=4:99:7", "__mldr_exec=5:99:7",
                         "__mldr_exec=01:99:7", "__mldr_exec=6:99:7x", "__mldr_exec=6:18446744073709551616:7"};
    for (size_t i = 0; i < sizeof(bad)/sizeof(bad[0]); ++i) {
        reset(bad[i], false); invoke();
        CHECK(!guest_started && !events[0] && exited == 1,
              "malformed carrier is rejected before loader registration or mapping");
    }
    reset(token, false); add_environment(token); environ = original_environment; invoke();
    CHECK(!guest_started && !events[0] && exited == 1, "duplicate original carriers cannot be hidden by getenv");
    reset("__mldr_exec=6:18446744073709551615:18446744073709551615", false);
    expected_process = expected_attempt = UINT64_MAX; invoke();
    CHECK(guest_started && arguments_ok && complete_calls == 1, "maximum uint64 identities reach begin and completion unchanged");
    reset("__mldr_exec_extra=ordinary", false); invoke();
    CHECK(guest_started && legacy_calls == 1 && !begin_calls && !complete_calls && getenv("__mldr_exec_extra"),
          "similar ordinary variable names are preserved without selecting managed exec");
}

#if MLDR_HAS_EXTERNAL_EMULATOR
static void invoke_selected_external(struct load_results* lr) {
    mldr_load_results = *lr;
    require(setenv("DARLING_EMULATOR_I386", "/controlled/emulator", 1) == 0 &&
            setenv("DARLING_EMULATOR_I386_LOADER", "/controlled/loader", 1) == 0,
            "external emulator configuration");
    if (!setjmp(outcome)) maybe_exec_external_emulator(CPU_TYPE_X86, arguments);
    unsetenv("DARLING_EMULATOR_I386");
    unsetenv("DARLING_EMULATOR_I386_LOADER");
}
#endif

static void retry_controls(void) {
    reset("__mldr_exec=6:99:7", false);
    struct load_results lr = {.argv = arguments, .envp = original_environment};
    process_special_env(&lr); mapping_conflict = true;
    ensure_top_range_free(&lr, true, 65536);
    CHECK(retry_calls == 1 && retry_carrier && !legacy_calls && !begin_calls && getenv(DSERVER_EXEC_ENV_NAME),
          "layout retry retains the exact carrier before registration and after returning failure");
    reset("__mldr_exec=6:99:7", false);
    lr = (struct load_results){.argv = arguments, .envp = original_environment};
    process_special_env(&lr);
#if MLDR_HAS_EXTERNAL_EMULATOR
    invoke_selected_external(&lr);
    CHECK(exited == 1 && !retry_calls && !legacy_calls && !begin_calls && getenv(DSERVER_EXEC_ENV_NAME) &&
          !getenv(EMU_EXTERNAL_GUEST_ENV),
          "external architecture handoff refuses managed startup before exec or environment mutation");
    reset(NULL, false);
    lr = (struct load_results){.has_initial_image = true};
    invoke_selected_external(&lr);
    CHECK(exited == 1 && !retry_calls && !legacy_calls && !begin_calls && !getenv(EMU_EXTERNAL_GUEST_ENV),
          "external architecture handoff refuses an owned initial image before replacing its loader");
#else
    if (!setjmp(outcome)) reexec32(arguments);
    CHECK(retry_calls == 1 && retry_carrier && !legacy_calls && !begin_calls && getenv(DSERVER_EXEC_ENV_NAME),
          "architecture re-exec carries the exact operation before registration");
#endif
}

static void image_carrier_controls(void) {
    const char* token = "__mldr_exec=6:99:7";
    const char* invalid[] = {"", "-1", "+1", "00", "01", "2147483648", "1x", " 1", "1 "};
    char field[80];
    for (size_t i = 0; i < sizeof(invalid) / sizeof(invalid[0]); ++i) {
        reset(token, false);
        snprintf(field, sizeof(field), "__mldr_exec_fd=%s", invalid[i]);
        add_environment(field); invoke();
        CHECK(!guest_started && !events[0] && exited == 1,
              "malformed image descriptor is rejected before loading or registration");
    }
    reset(NULL, false); add_environment("__mldr_exec_fd=42"); invoke();
    CHECK(!guest_started && !events[0] && exited == 1,
          "an image descriptor without an exec tuple cannot select initial launch");
    reset(token, false); add_environment("__mldr_exec_fd=42"); add_environment("__mldr_exec_fd=43"); invoke();
    CHECK(!guest_started && !events[0] && exited == 1,
          "duplicate image descriptor fields are rejected using the original environment");
    const char* accepted[] = {"__mldr_exec_fd=0", "__mldr_exec_fd=2147483647"};
    for (size_t i = 0; i < 2; ++i) {
        reset(token, false); expected_image_fd = i ? INT_MAX : 0;
        add_environment(accepted[i]); invoke();
        CHECK(guest_started && arguments_ok && begin_calls == 1 && !native_carrier && !original_carrier && !guest_carrier,
              "canonical image descriptor bounds reach check-in and are removed from all environments");
    }
    reset(token, true); expected_image_fd = 42;
    add_environment("__mldr_exec_fd=42"); add_environment("TAIL=retained");
    memcpy(native_environment, original_environment, sizeof(native_environment)); invoke();
    CHECK(guest_started && arguments_ok && !native_carrier && !original_carrier && !guest_carrier &&
          getenv("TAIL") && !strcmp(getenv("TAIL"), "retained") && ordinary_env_preserved,
          "separate environment arrays remove both middle private fields without moving surviving strings");
    reset(NULL, false); add_environment("__mldr_exec_fd_extra=ordinary"); invoke();
    CHECK(guest_started && legacy_calls == 1 && !begin_calls && getenv("__mldr_exec_fd_extra"),
          "a similarly named image variable does not select a descriptor handoff");

    reset(token, false); expected_image_fd = 42; add_environment("__mldr_exec_fd=42");
    struct load_results lr = {.argv = arguments, .envp = original_environment};
    process_special_env(&lr); mapping_conflict = true;
    ensure_top_range_free(&lr, true, 65536);
    CHECK(retry_calls == 1 && retry_carrier && retry_image && !begin_calls && getenv(DSERVER_EXEC_IMAGE_ENV_NAME),
          "returning layout retry preserves the exact tuple and image descriptor fields");
    reset(token, false); expected_image_fd = 42; add_environment("__mldr_exec_fd=42");
    lr = (struct load_results){.argv = arguments, .envp = original_environment};
    process_special_env(&lr);
#if MLDR_HAS_EXTERNAL_EMULATOR
    invoke_selected_external(&lr);
    CHECK(exited == 1 && !retry_calls && !begin_calls && getenv(DSERVER_EXEC_IMAGE_ENV_NAME) &&
          !getenv(EMU_EXTERNAL_GUEST_ENV),
          "external handoff refusal preserves the owned image carrier before registration");
#else
    if (!setjmp(outcome)) reexec32(arguments);
    CHECK(retry_calls == 1 && retry_carrier && retry_image && !begin_calls && getenv(DSERVER_EXEC_IMAGE_ENV_NAME),
          "architecture re-exec preserves the image descriptor before registration");
#endif
}

#if MLDR_HOST_CONTEXT
static void terminate_on_guest_stack(void) {
    __darling_thread_terminate((void*)42, 123, 0);
    abort();
}
#endif

static void termination_controls(void) {
    for (volatile int explicit = 0; explicit < 2; ++explicit) {
        for (volatile int failing = 0; failing < 2; ++failing) {
            arguments_ok = true; checkout_calls = explicit_checkout_calls = 0;
            checkout_error = failing ? -EIO : 0; t_server_socket = explicit ? 51 : -1;
#if MLDR_HOST_CONTEXT
            sigset_t before, after;
            static unsigned char guest_stack[128 * 1024];
            ucontext_t host, guest;
            require(!pthread_sigmask(SIG_SETMASK, NULL, &before), "read test thread mask");
            require(getcontext(&guest) == 0, "initialize test guest context");
            guest.uc_stack = (stack_t){.ss_sp = guest_stack, .ss_size = sizeof(guest_stack)};
            guest.uc_link = NULL;
            makecontext(&guest, terminate_on_guest_stack, 0);
            t_host_context = &host;
            require(swapcontext(&host, &guest) == 0, "return from a distinct guest stack");
            require(!pthread_sigmask(SIG_SETMASK, &before, &after), "restore test thread mask");
            CHECK(!t_host_context && sigismember(&after, SIGUSR1) == 1,
                  "thread checkout consumes the host context and leaves signals blocked");
#else
            if (!setjmp(t_jmpbuf)) __darling_thread_terminate((void*)42, 123, 0);
#endif
            CHECK(arguments_ok && checkout_calls == (unsigned)!explicit && explicit_checkout_calls == (unsigned)explicit &&
                  t_freeaddr == (void*)42 && t_freesize == 123,
                  "native thread teardown supplies null exec outputs and preserves its exit route");
        }
    }
}

static bool retry_stack_string(const char* value, const char* expected) {
    uintptr_t address = (uintptr_t)value;
    uintptr_t limit = (uintptr_t)stack_storage + sizeof(stack_storage);
    size_t length = strlen(expected) + 1;
    return address >= (uintptr_t)stack_storage && address >= mldr_load_results.stack_top &&
        address < limit && length <= limit - address && !memcmp(value, expected, length);
}

// Linux supplied the contiguous argument strings on the final self-exec.
// Inspect the actual loader's move and the stack left by start_thread.
static void retry_startup(int argc, char** argv, bool separate) {
    if (separate) {
        require(setenv("NATIVE_ONLY", "extra", 1) == 0 && environ != original_environment,
                "separate native environ after layout retry");
    }
    char descriptor[32];
    snprintf(descriptor, sizeof(descriptor), "%d", retry_pipe);
    const char* expected[] = {"--retry-carrier", descriptor, separate ? "separate" : "shared",
                              "", "two words", "a\tb", "caf\xc3\xa9"};
    const char* kept[] = {"KEEP_ONE=first", "KEEP_TWO=second", "EXTRA=one", "EMPTY=",
                          "EXTRA=two words", "UTF8=caf\xc3\xa9"};
    size_t count = sizeof(expected) / sizeof(expected[0]);
    size_t entries = sizeof(kept) / sizeof(kept[0]);
    char* base = argv[0];
    size_t prefix = strlen(base) + 1;
    real_retry = mapping_conflict = false;
    invoke_loader(argc, argv);
    require(guest_started && arguments_ok && !strcmp(events, MANAGED_LAUNCH_EVENTS) &&
            !guest_carrier && !native_carrier && !original_carrier && ordinary_env_preserved,
            "ordinary retry reaches controlled guest entry after completion");
    unsigned long* words = (unsigned long*)mldr_load_results.stack_top;
    require(words[1] == count && mldr_load_results.argc == count && mldr_load_results.envc == entries,
            "post-retry guest vector lengths");
    char** args = (char**)&words[2];
    for (size_t i = 0; i < count; ++i) {
        require(!strcmp(base, expected[i]) && argv[i] == args[i] &&
                retry_stack_string(args[i], expected[i]),
                "moved argument bytes and guest pointers");
        base += strlen(expected[i]) + 1;
    }
    require(!argv[count] && !args[count], "post-retry argument terminators");
    for (size_t i = 0; i < prefix; ++i)
        require(!base[i], "cleared suffix after moving argument strings");
    char** env = args + count + 1;
    for (size_t i = 0; i < entries; ++i)
        require(env[i] == original_environment[i] && retry_stack_string(env[i], kept[i]),
                "post-retry guest environment order and bytes");
    require(!env[entries] && !original_environment[entries] && !!getenv("NATIVE_ONLY") == separate,
            "guest environment ends before any separate native addition");
}

static void retry_child(int argc, char** argv) {
    char** inherited = environ;
    reset(NULL, false);
    original_environment = environ = inherited;
    real_retry = mapping_conflict = true;
    expected_process = 99; expected_attempt = 7;
    retry_pipe = atoi(argv[2]);
    dserver_exec_transition_t transition; bool present;
    if (!dserver_exec_transition_from_env((const char* const*)environ, &transition, &present) || !present ||
        transition.process_identity != 99 || transition.attempt != 7) _exit(4);
    if (!dserver_exec_image_from_env((const char* const*)environ, &expected_image_fd, &present) || !present) _exit(4);
    char bytes[4];
    if (pread(expected_image_fd, bytes, sizeof(bytes), 0) != sizeof(bytes) || memcmp(bytes, "held", sizeof(bytes))) _exit(4);
    struct load_results lr = {.argv = argv};
    ensure_top_range_free(&lr, true, 65536);
    if (!getenv(LAYOUT_RETRY_ENV) || strcmp(getenv(LAYOUT_RETRY_ENV), "8")) _exit(5);
    bool separate = !strcmp(argv[3], "separate");
    retry_startup(argc, argv, separate);
    if (write(retry_pipe, separate ? "S" : "D", 1) != 1) _exit(5);
    _exit(0);
}

static void native_retry_control(bool separate) {
    environ = original_environ;
    int pipefd[2]; require(pipe(pipefd) == 0, "native retry pipe");
    char name[] = "darling-mldr-retry-XXXXXX";
    int writer = mkstemp(name); require(writer >= 0, "native retry source");
    require(write(writer, "held", 4) == 4, "native retry source bytes");
    int source = open(name, O_RDONLY);
    require(source >= 0 && unlink(name) == 0 && close(writer) == 0, "unlinked read-only retry source");
    fflush(NULL);
    pid_t child = fork(); require(child >= 0, "native retry child");
    if (child == 0) {
        close(pipefd[0]); char descriptor[32]; snprintf(descriptor, sizeof(descriptor), "%d", pipefd[1]);
        char image[64]; snprintf(image, sizeof(image), DSERVER_EXEC_IMAGE_ENV_NAME "=%d", source);
        reset("__mldr_exec=6:99:7", false);
        add_environment("EXTRA=one");
        add_environment(image);
        add_environment("EMPTY=");
        add_environment("EXTRA=two words");
        add_environment(LAYOUT_RETRY_ENV "=7");
        add_environment("UTF8=caf\xc3\xa9");
        char* args[] = {"mldr!/guest/control", "--retry-carrier", descriptor, separate ? "separate" : "shared",
                        "", "two words", "a\tb", "caf\xc3\xa9", NULL};
        execv("/proc/self/exe", args); _exit(7);
    }
    close(pipefd[1]);
    char observed[4] = {0}; size_t used = 0; bool blocked = false;
    for (;;) {
        struct pollfd wait = {.fd = pipefd[0], .events = POLLIN};
        if (poll(&wait, 1, 3000) <= 0) { blocked = true; break; }
        char byte; ssize_t amount = read(pipefd[0], &byte, 1);
        if (!amount) break;
        if (amount != 1 || used >= sizeof(observed) - 1) { blocked = true; break; }
        observed[used++] = byte;
    }
    if (blocked) kill(child, SIGKILL);
    close(pipefd[0]); int status;
    require(waitpid(child, &status, 0) == child, "reap native retry child");
    close(source);
    CHECK(!blocked && WIFEXITED(status) && WEXITSTATUS(status) == 0 && !strcmp(observed, separate ? "HS" : "HD"),
          separate ? "native retry preserves source, arguments and guest environment with separate environ" :
                     "native retry preserves source, arguments and guest environment with shared environ");
}

#ifdef MLDR_TEST_SUDO_ARGS
/* Used only by the separately compiled sudo environment hooks. */
char** mldr_test_guest_env;
#endif

int main(int argc, char** argv) {
    original_environ = environ;
#if defined(MLDR_TEST_SUDO_ARGS) || defined(MLDR_TEST_SUDO_CLI)
    bool visudo = false;
#ifdef MLDR_TEST_SUDO_CLI
    visudo = argc > 1 && !strcmp(argv[0], "mldr!/guest/visudo");
#endif
    if (argc > 1 && (visudo || !strcmp(argv[0], "mldr!/guest/sudo"))) {
        char invocation[256];
        require(strlen(argv[1]) < sizeof(invocation), "bounded sudo invocation name");
        strcpy(invocation, argv[1]);
        reset(NULL, true);
        native_environment[environment_count] = "NATIVE_ONLY=extra";
        native_environment[environment_count + 1] = NULL;
#ifdef MLDR_TEST_SUDO_CLI
        add_environment("LC_ALL=C");
#else
        add_environment("LABEL=two words=three");
        add_environment("EMPTY=");
        add_environment("LABEL=second");
#endif
        invoke_loader(argc, argv);
        require(guest_started && arguments_ok && !strcmp(events, INITIAL_LAUNCH_EVENTS),
                "ordinary startup reached the host sudo fixture");
        unsigned long* words = (unsigned long*)mldr_load_results.stack_top;
        require(words[1] == (unsigned long)(argc - 1), "sudo argument count");
        char** args = (char**)&words[2];
        char** env = args + argc;
        require(mldr_load_results.envc <= environment_count &&
                !env[mldr_load_results.envc], "terminated guest environment");
        char** apple = env + mldr_load_results.envc + 1;
        require(args[0] && !strcmp(args[0], invocation), "loader preserves the invocation name");
        require(apple[0] && !strcmp(apple[0], visudo ? "executable_path=/guest/visudo" : "executable_path=/guest/sudo"),
                "loader executable path is independent of the invocation name");
        require(getenv("NATIVE_ONLY") && !getenv("LABEL"), "distinct native environment");
#ifdef MLDR_TEST_SUDO_CLI
        /* The loader stops at controlled entry. Give the exact vectors to
         * the uninstalled Linux programs without linking any test doubles. */
        require(getuid() && geteuid() && prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) == 1,
                "native CLI controls require unprivileged no-new-privileges execution");
        require(argc == 3 && args[1] && !args[2] &&
                (!strcmp(args[1], "--version") || !strcmp(args[1], "-V") ||
                 (visudo && (!strcmp(args[1], "--help") || !strcmp(args[1], "-h")))),
                "only the CLI version and visudo help controls are supported");
        require(mldr_load_results.envc == 3 && !strcmp(env[0], "KEEP_ONE=first") &&
                !strcmp(env[1], "KEEP_TWO=second") && !strcmp(env[2], "LC_ALL=C"),
                "native CLI receives only the synthetic guest environment");
        execve(visudo ? "./plugins/sudoers/visudo" : "./src/sudo", args, env);
        perror("execve native CLI");
        return 127;
#else
        extern int check_sudo_args(int, char**);
        mldr_test_guest_env = env;
        return check_sudo_args(argc - 1, args);
#endif
    }
#endif
    if (argc > 1 && !strcmp(argv[1], "--retry-carrier")) {
        if (argc != 8 || strcmp(argv[0], "mldr!/guest/control")) _exit(4);
        retry_child(argc, argv);
    }
    registration_controls(); startup_controls(); retry_controls(); image_carrier_controls(); termination_controls();
    native_retry_control(false);
    native_retry_control(true);
    environ = original_environ;
    printf("loader exec checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
