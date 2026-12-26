/* SPDX-License-Identifier: GPL-3.0-or-later
 * Actual load/load_from_fd/load_fat and code-signing gate bodies. Native
 * descriptors, pathname changes, fat selection and sealed copies remain real.
 * The architecture mapper and signature RPC are controlled boundaries: no
 * executable code or credential policy is implemented by this fixture.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <setjmp.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wattributes"
#pragma GCC diagnostic ignored "-Wunused-function"
#include <darlingserver/rpc.h>
#pragma GCC diagnostic pop
#include <darlingserver/rpc-supplement.h>
#include "loader.h"
#include "fat_slice.h"
#include "image_protection.h"
#if MLDR_HAS_EXTERNAL_EMULATOR
#include "emu/emu_external.h"
#endif

/* Public format/flag values; the inert files are never executed. */
typedef int32_t cpu_type_t;
#ifndef CPU_TYPE_X86
#define CPU_TYPE_X86 7
#endif
#define CPU_ARCH_ABI64 0x01000000
#ifndef CPU_TYPE_X86_64
#define CPU_TYPE_X86_64 (CPU_TYPE_X86 | CPU_ARCH_ABI64)
#endif
#ifndef MH_MAGIC
#define MH_MAGIC 0xfeedfaceu
#define MH_CIGAM 0xcefaedfeu
#define MH_MAGIC_64 0xfeedfacfu
#define MH_CIGAM_64 0xcffaedfeu
#endif
#define CS_VALID 0x00000001u
#define CS_GET_TASK_ALLOW 0x00000004u
#define CS_RUNTIME 0x00010000u

static unsigned checks, failures, file_sequence;
#define CHECK(condition, label) do { ++checks; if (!(condition)) { ++failures; \
    printf("FAIL: %s\n", label); } else printf("PASS: %s\n", label); } while (0)
static void require(bool condition, const char* label) {
    if (!condition) { fprintf(stderr, "BLOCKED: %s (errno=%d)\n", label, errno); exit(2); }
}

static const char* fixture_directory;
static char source_path[4096], dyld_path[4096];
static const char* exec_path = "inert-source";
static int tracked_source, expected_source, original_writer;
static unsigned source_closes, path_opens, main_calls, dyld_calls, register_calls, retry_calls;
static int registered_fd, mapping_fd, exit_status, read_error;
static uint32_t signing_policy;
static off_t selected_offset;
static bool source_seen, dyld_seen, use_gate, load_dyld, change_after_gate, refuse_seen;
static bool registered_source, registered_snapshot, snapshot_closed;
static char source_bytes[4], mapping_bytes[4], dyld_bytes[4];
static jmp_buf outcome;

static _Noreturn void controlled_exit(int status) { exit_status = status; longjmp(outcome, 1); }
static _Noreturn void refuse_executable(const char* problem) { (void)problem; refuse_seen = true; controlled_exit(1); }
static int controlled_open(const char* path, int flags) { ++path_opens; return open(path, flags); }
static int controlled_close(int fd) {
    if (fd == tracked_source) ++source_closes;
    return close(fd);
}
#if MLDR_EXPLICIT_SLICE
static ssize_t controlled_pread(int fd, void* buffer, size_t capacity, off_t offset) {
    if (read_error) { errno = read_error; return -1; }
    return pread(fd, buffer, capacity, offset);
}
#else
static ssize_t controlled_read(int fd, void* buffer, size_t capacity) {
    if (read_error) { errno = read_error; return -1; }
    return read(fd, buffer, capacity);
}
#endif

int dserver_rpc_cs_get_state(int32_t pid, void* output, uint64_t size) {
    require(pid == 0 && size == sizeof(dserver_cs_state_t), "code-signing state boundary");
    dserver_cs_state_t* state = output;
    memset(state, 0, size);
    state->code_signing_policy = signing_policy;
    state->status = dserver_cs_status_valid;
    return 0;
}
int dserver_rpc_cs_register_image(int fd, uint64_t offset, uint32_t* flags) {
    ++register_calls; registered_fd = fd;
    struct stat source, image;
    require(fstat(expected_source, &source) == 0 && fstat(fd, &image) == 0,
            "held source and registered image observations");
    registered_source = source.st_dev == image.st_dev && source.st_ino == image.st_ino;
    int seals = fcntl(fd, F_GET_SEALS);
    registered_snapshot = !registered_source && seals >= 0 &&
        (seals & (F_SEAL_SEAL | F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK)) ==
                 (F_SEAL_SEAL | F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK);
    require(offset == (uint64_t)selected_offset, "selected slice reaches signature boundary");
    *flags = CS_VALID;
    return 0;
}
int dserver_rpc_cs_has_launch_requirement(bool* required) {
    require(required != NULL, "launch requirement query boundary");
    *required = false;
    return 0;
}
int dserver_rpc_cs_register_launch_image(int fd, uint64_t offset, uint32_t* flags) {
    return dserver_rpc_cs_register_image(fd, offset, flags);
}
int dserver_rpc_cs_get_executable_hashes(void* hashes) {
    require(hashes != NULL, "executable hash query boundary");
    return -ENOENT;
}
int dserver_rpc_get_system_config(void* output, uint64_t size) {
    require(size == sizeof(dserver_system_config_t), "system configuration boundary");
    memset(output, 0, size); return 0;
}
#include "image-gate.inc"

static void load(const char*, cpu_type_t, bool, char**, struct load_results*);
static void load_fat(int, cpu_type_t, bool, char**, struct load_results*);
#if MLDR_HAS_IMAGE_PROTOCOL
static void load_from_fd(int, const char*, cpu_type_t, bool, char**, struct load_results*);
#endif
#if MLDR_HAS_EXTERNAL_EMULATOR
static void maybe_exec_external_emulator(uint32_t type, char** argv) { (void)type; (void)argv; }
static bool big_endian_guest_in_process(bool value) { (void)value; return false; }
static void require_i386_in_process(void) { }
#else
static void reexec32(char** argv) { (void)argv; ++retry_calls; longjmp(outcome, 3); }
#endif

#if MLDR_EXPLICIT_SLICE
#define SLICE_PARAM off_t offset,
#define SLICE_ARG offset,
#else
#define SLICE_PARAM
#define SLICE_ARG
#endif
static void load64(int fd, SLICE_PARAM bool dylinker, struct load_results* lr) {
    if (dylinker) {
        ++dyld_calls;
        dyld_seen = fd != expected_source && fcntl(expected_source, F_GETFD) >= 0 &&
            pread(fd, dyld_bytes, sizeof(dyld_bytes), 4) == sizeof(dyld_bytes);
        return;
    }
    ++main_calls;
#if MLDR_EXPLICIT_SLICE
    selected_offset = offset;
#else
    selected_offset = lseek(fd, 0, SEEK_CUR);
#endif
    source_seen = fd == expected_source && pread(fd, source_bytes, sizeof(source_bytes), selected_offset + 4) == sizeof(source_bytes);
    mapping_fd = use_gate ? code_signing_gate(fd, (uint64_t)selected_offset, lr) : fd;
    if (change_after_gate)
        require(pwrite(original_writer, "edit", 4, selected_offset + 4) == 4, "permitted concurrent source write");
    require(pread(mapping_fd, mapping_bytes, sizeof(mapping_bytes), selected_offset + 4) == sizeof(mapping_bytes), "mapping-boundary bytes");
    if (load_dyld) load(dyld_path, CPU_TYPE_X86_64, true, NULL, lr);
    /* Mirrors the unchanged mapper's ownership boundary: its snapshot is
     * distinct; the actual outer load below still owns the source. */
    if (mapping_fd != fd) {
        require(close(mapping_fd) == 0, "release controlled mapping snapshot");
        snapshot_closed = fcntl(mapping_fd, F_GETFD) < 0 && errno == EBADF;
    }
}
#if MLDR_HAS_EXTERNAL_EMULATOR
static void load32(int fd, SLICE_PARAM bool dylinker, struct load_results* lr) { load64(fd, SLICE_ARG dylinker, lr); }
#endif

#define exit controlled_exit
#define abort() controlled_exit(134)
#define open controlled_open
#define close controlled_close
#if MLDR_EXPLICIT_SLICE
#define pread controlled_pread
#else
#define read controlled_read
#endif
#include "image-load.inc"
#undef pread
#undef read
#undef close
#undef open
#undef abort
#undef exit

static void reset(void) {
    tracked_source = expected_source = original_writer = -1;
    source_closes = path_opens = main_calls = dyld_calls = register_calls = retry_calls = 0;
    registered_fd = mapping_fd = -1; exit_status = read_error = 0;
    signing_policy = dserver_code_signing_policy_off;
    selected_offset = -1;
    source_seen = dyld_seen = use_gate = load_dyld = change_after_gate = refuse_seen = false;
    registered_source = registered_snapshot = snapshot_closed = false;
    memset(source_bytes, 0, sizeof(source_bytes));
    memset(mapping_bytes, 0, sizeof(mapping_bytes));
    memset(dyld_bytes, 0, sizeof(dyld_bytes));
}
static int create_image(char* path, const void* bytes, size_t length, int* writer) {
    require(snprintf(path, 4096, "%s/source-%u", fixture_directory, ++file_sequence) < 4096, "private source path");
    int writable = open(path, O_CREAT | O_EXCL | O_RDWR | O_CLOEXEC, 0600);
    require(writable >= 0 && write(writable, bytes, length) == (ssize_t)length, "create inert image bytes");
    int reader = open(path, O_RDONLY);
    require(reader >= 0, "open original read-only source");
    if (writer) *writer = writable; else close(writable);
    return reader;
}
static int thin_image(char* path, const char marker[4], uint32_t magic, int* writer) {
    unsigned char bytes[16] = {0};
    memcpy(bytes, &magic, sizeof(magic)); memcpy(bytes + 4, marker, 4);
    return create_image(path, bytes, sizeof(bytes), writer);
}
static void bind_image(struct load_results* lr, int fd) {
    memset(lr, 0, sizeof(*lr));
#if MLDR_HAS_IMAGE_PROTOCOL
    lr->has_exec_image = true; lr->exec_image_fd = fd;
#endif
    tracked_source = expected_source = fd;
}
static int invoke(struct load_results* lr, bool dylinker) {
    int result = setjmp(outcome);
    if (!result) load(source_path, 0, dylinker, NULL, lr);
    return result;
}
static void cleanup_source(int fd) {
    if (fd >= 0 && fcntl(fd, F_GETFD) >= 0) close(fd);
    if (original_writer >= 0) close(original_writer);
    original_writer = -1;
    if (source_path[0]) unlink(source_path);
}
static void ordinary_handoff(void) {
    reset(); int fd = thin_image(source_path, "orig", MH_MAGIC_64, NULL);
    struct load_results lr; bind_image(&lr, fd);
    require(lseek(fd, 256, SEEK_SET) == 256, "classification leaves a nonzero offset");
#if MLDR_EXPLICIT_SLICE
    int alias = dup(fd);
    require(alias >= 0, "duplicate source");
#endif
    CHECK(invoke(&lr, false) == 0 && main_calls == 1 && source_seen && !memcmp(source_bytes, "orig", 4),
          "actual loader consumes the original source at the start of the thin image");
#if MLDR_EXPLICIT_SLICE
    CHECK(lseek(alias, 0, SEEK_CUR) == 256, "loading preserves the shared source position");
    close(alias);
#endif
    CHECK(path_opens == 0 && selected_offset == 0, "bound thin-image loading never opens the diagnostic pathname");
    CHECK(source_closes == 1 && fcntl(fd, F_GETFD) < 0 && errno == EBADF,
          "successful outer load closes its original source exactly once");
#if MLDR_HAS_IMAGE_PROTOCOL
    CHECK(lr.exec_image_fd == -1 && lr.has_exec_image, "source ownership slot is retired without changing the managed route");
#endif
    int reused = open(source_path, O_RDONLY);
    require(reused >= 0, "reuse released source descriptor slot");
    if (reused != fd) {
        require(dup2(reused, fd) == fd && close(reused) == 0, "place independent object in released descriptor slot");
        reused = fd;
    }
    CHECK(fcntl(reused, F_GETFD) >= 0 && source_closes == 1, "closed source number can be reused by an independent live descriptor");
    close(reused); cleanup_source(fd);
}
static void changed_names(void) {
    reset(); int fd = thin_image(source_path, "orig", MH_MAGIC_64, NULL);
    struct load_results lr; bind_image(&lr, fd);
    char alias[4096]; require(snprintf(alias, sizeof(alias), "%s/alias", fixture_directory) < (int)sizeof(alias), "alias path");
    require(link(source_path, alias) == 0 && unlink(source_path) == 0, "link and remove original name");
    int replacement = open(source_path, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
    uint32_t magic = MH_MAGIC_64;
    require(replacement >= 0 && write(replacement, &magic, 4) == 4 && write(replacement, "swap", 4) == 4,
            "replace diagnostic pathname with a distinct object");
    close(replacement); require(unlink(alias) == 0, "remove final original alias");
    CHECK(invoke(&lr, false) == 0 && source_seen && !memcmp(mapping_bytes, "orig", 4) && !path_opens,
          "rename-style pathname replacement and last unlink cannot replace the held main image");
    CHECK(source_closes == 1, "unlinked original ownership is released once after loading");
    cleanup_source(fd);
}
static void put32(unsigned char* destination, uint32_t value) {
    for (unsigned i = 0; i < 4; ++i) destination[i] = (unsigned char)(value >> (24 - 8 * i));
}
static void fat_and_retry(void) {
    reset(); unsigned char bytes[80] = {0};
    put32(bytes, 0xcafebabeu); put32(bytes + 4, 1); put32(bytes + 8, CPU_TYPE_X86_64);
    put32(bytes + 12, 3); put32(bytes + 16, 64); put32(bytes + 20, 16); put32(bytes + 24, 4);
    uint32_t magic = MH_MAGIC_64; memcpy(bytes + 64, &magic, 4); memcpy(bytes + 68, "fat!", 4);
    int fd = create_image(source_path, bytes, sizeof(bytes), NULL);
    struct load_results lr; bind_image(&lr, fd);
    CHECK(invoke(&lr, false) == 0 && source_seen && selected_offset == 64 && !memcmp(mapping_bytes, "fat!", 4) && !path_opens,
          "actual fat selector uses the retained whole file and passes its selected slice offset");
    CHECK(source_closes == 1, "fat-file loading releases the original whole-file reference once");
    cleanup_source(fd);
    reset(); fd = thin_image(source_path, "x86!", MH_MAGIC, NULL); bind_image(&lr, fd);
#if MLDR_HAS_EXTERNAL_EMULATOR
    CHECK(invoke(&lr, false) == 0 && source_seen && main_calls == 1 && !path_opens && !retry_calls,
          "thin 32-bit selection maps its retained source through the in-process architecture boundary");
    CHECK(source_closes == 1 && fcntl(fd, F_GETFD) < 0 && errno == EBADF,
          "in-process architecture mapping releases its held source once after mapping completes");
#else
    CHECK(invoke(&lr, false) == 3 && retry_calls == 1 && !main_calls && !path_opens,
          "thin 32-bit selection requests architecture retry without reopening the source");
    CHECK(source_closes == 0 && fcntl(fd, F_GETFD) >= 0, "architecture retry retains the inherited source for the replacement loader");
#endif
    cleanup_source(fd);
}
static void path_roles(void) {
    reset(); int fd = thin_image(source_path, "orig", MH_MAGIC_64, NULL);
    struct load_results lr = {0}; expected_source = fd;
    CHECK(invoke(&lr, false) == 0 && path_opens == 1 && !source_seen && !memcmp(mapping_bytes, "orig", 4),
          "initial and descriptor-free script routes retain their pathname open");
    CHECK(fcntl(fd, F_GETFD) >= 0 && !source_closes, "path-route ownership does not consume an unrelated caller descriptor");
    cleanup_source(fd);
    reset(); fd = thin_image(source_path, "orig", MH_MAGIC_64, NULL); bind_image(&lr, fd);
    int dyld = thin_image(dyld_path, "dyld", MH_MAGIC_64, NULL); close(dyld); load_dyld = true;
    CHECK(invoke(&lr, false) == 0 && source_seen && dyld_seen && dyld_calls == 1 && path_opens == 1 && !memcmp(dyld_bytes, "dyld", 4),
          "recursive dyld loading opens its separate path while retaining the original main source");
    CHECK(source_closes == 1, "dyld completion does not close the main source before the outer load finishes");
    unlink(dyld_path); cleanup_source(fd);
}
static void snapshot_roles(void) {
    for (unsigned enforced = 0; enforced < 2; ++enforced) {
        reset(); int fd = thin_image(source_path, "orig", MH_MAGIC_64, &original_writer);
        struct load_results lr; bind_image(&lr, fd);
        use_gate = change_after_gate = true;
        signing_policy = enforced ? dserver_code_signing_policy_enforce : dserver_code_signing_policy_off;
        CHECK(invoke(&lr, false) == 0 && source_seen && register_calls == 1 && !refuse_seen,
              "actual code-signing gate receives the retained original image source");
        if (enforced) {
            CHECK(registered_snapshot && !registered_source && registered_fd != fd && snapshot_closed && !memcmp(mapping_bytes, "orig", 4),
                  "enforce preserves a distinct sealed mapping snapshot after a permitted source write");
        } else {
            CHECK(registered_source && !registered_snapshot && registered_fd == fd && !memcmp(mapping_bytes, "edit", 4),
                  "ordinary pinned-source mapping still observes permitted content mutation");
        }
        char changed[4]; require(pread(original_writer, changed, 4, 4) == 4, "observe actual source mutation");
        CHECK(!memcmp(changed, "edit", 4) && source_closes == 1,
              "snapshot selection neither relabels nor leaks the separately owned original source");
        cleanup_source(fd);
    }
}
static void rejected_sources(void) {
    for (unsigned kind = 0; kind < 5; ++kind) {
        reset(); int original = thin_image(source_path, "orig", MH_MAGIC_64, NULL);
        int fd = -1, pipefd[2] = {-1, -1};
        if (kind == 0) { fd = original; close(original); original = -1; }
        if (kind == 1) fd = open(source_path, O_RDWR);
        if (kind == 2) fd = open(source_path, O_PATH);
        if (kind == 3) fd = open(fixture_directory, O_RDONLY | O_DIRECTORY);
        if (kind == 4) { require(pipe(pipefd) == 0, "nonregular source pipe"); fd = pipefd[0]; }
        require(fd >= 0, "invalid-source control descriptor");
        struct load_results lr; bind_image(&lr, fd);
        CHECK(invoke(&lr, false) == 1 && exit_status == 1 && !main_calls && !path_opens,
              "invalid, writable, path-only or nonregular source fails without pathname fallback");
        if (fd >= 0 && fcntl(fd, F_GETFD) >= 0) close(fd);
        if (pipefd[1] >= 0) close(pipefd[1]);
        cleanup_source(original);
    }
    reset(); int fd = thin_image(source_path, "orig", MH_MAGIC_64, NULL);
    struct load_results lr; bind_image(&lr, fd); read_error = EIO;
    CHECK(invoke(&lr, false) == 1 && exit_status == 1 && !main_calls && !path_opens,
          "source read failure cannot recover by opening the diagnostic path");
    cleanup_source(fd);
}
static void descriptor_zero(void) {
    reset(); int fd = thin_image(source_path, "zero", MH_MAGIC_64, NULL);
    fflush(NULL); pid_t child = fork(); require(child >= 0, "descriptor-zero child");
    if (!child) {
        alarm(3);
        if (dup2(fd, 0) != 0) _exit(2);
        if (fd != 0) close(fd);
        struct load_results lr; bind_image(&lr, 0);
        int result = invoke(&lr, false);
        _exit(result == 0 && source_seen && !path_opens && source_closes == 1 &&
              fcntl(0, F_GETFD) < 0 && !memcmp(mapping_bytes, "zero", 4) ? 0 : 1);
    }
    int status; require(waitpid(child, &status, 0) == child, "reap descriptor-zero child");
    CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0,
          "descriptor zero is consumed as an owned source and closed exactly once");
    cleanup_source(fd);
}
#if MLDR_HAS_INITIAL_IMAGE
static int sealed_source(void) {
    int writer = memfd_create("loader-initial-control", MFD_ALLOW_SEALING | MFD_CLOEXEC);
    uint32_t magic = MH_MAGIC_64;
    require(writer >= 0 && write(writer, &magic, 4) == 4 && write(writer, "init", 4) == 4,
        "create inert initial source");
    require(fcntl(writer, F_ADD_SEALS, F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL) == 0,
        "seal initial source");
    char path[64]; snprintf(path, sizeof(path), "/proc/self/fd/%d", writer);
    int reader = open(path, O_RDONLY); require(reader >= 0, "read-only sealed initial source");
    close(writer);
    return reader;
}

#ifdef MLDR_SEALED_IMAGE_MAX
static void selected_sources(void) {
    reset();
    int fd = sealed_source();
    struct load_results lr;
    bind_image(&lr, fd);
    lr.has_exec_transition = lr.exec_path_is_guest = true;
    signing_policy = dserver_code_signing_policy_enforce;
    use_gate = true;
    CHECK(invoke(&lr, false) == 0 && source_seen && register_calls == 1 &&
          registered_source && registered_fd == fd && mapping_fd == fd && !registered_snapshot &&
          !memcmp(mapping_bytes, "init", 4) && !path_opens && source_closes == 1 && lr.exec_image_fd == -1,
          "selected replacement registers and maps the exact sealed source once");
    cleanup_source(fd);

    reset();
    fd = thin_image(source_path, "orig", MH_MAGIC_64, NULL);
    bind_image(&lr, fd);
    lr.has_exec_transition = lr.exec_path_is_guest = true;
    CHECK(invoke(&lr, false) == 1 && !main_calls && !path_opens,
          "selected replacement refuses an ordinary unsealed source before classification");
    cleanup_source(fd);
}

#endif
static void initial_sources(void) {
    for (unsigned enforced = 0; enforced < 2; ++enforced) {
        reset();
        int reader = sealed_source();
        struct load_results lr = {0};
        lr.has_initial_image = true; lr.initial_image_fd = reader;
        tracked_source = expected_source = reader;
        signing_policy = enforced ? dserver_code_signing_policy_enforce : dserver_code_signing_policy_off;
        use_gate = true;
        int result = invoke(&lr, false);
        if (enforced) {
            CHECK(result == 0 && source_seen && registered_snapshot && !memcmp(mapping_bytes, "init", 4),
                "initial source reaches existing enforcement and sealed mapping without an exec identity");
            CHECK(!path_opens && source_closes == 1 && lr.initial_image_fd == -1 && !lr.has_exec_transition,
                "initial source closes once with no pathname fallback or fake exec transition");
        } else {
            CHECK(result == 1 && refuse_seen && register_calls == 0 && !path_opens,
                "initial owned-image route refuses absent enforcement before registration or mapping");
        }
        cleanup_source(reader);
    }
    reset(); int fd = thin_image(source_path, "orig", MH_MAGIC_64, NULL);
    struct load_results lr = {0}; lr.has_initial_image = true; lr.initial_image_fd = fd;
    tracked_source = expected_source = fd;
    CHECK(invoke(&lr, false) == 1 && !main_calls && !path_opens,
        "unsealed initial image is refused without reopening its diagnostic name");
    cleanup_source(fd);
}
#endif
int main(int argc, char** argv) {
    require(argc == 2, "private fixture directory argument"); fixture_directory = argv[1];
    alarm(15);
    ordinary_handoff(); changed_names(); fat_and_retry(); path_roles(); snapshot_roles(); rejected_sources(); descriptor_zero();
#if MLDR_HAS_INITIAL_IMAGE
    initial_sources();
#ifdef MLDR_SEALED_IMAGE_MAX
    selected_sources();
#endif
#endif
    printf("loader image checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
