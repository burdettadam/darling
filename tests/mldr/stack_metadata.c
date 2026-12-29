/* SPDX-License-Identifier: GPL-3.0-or-later
 * Actual stack construction with controlled elf_calls providers. These host
 * controls cover the published byte extent and independent Apple strings;
 * they do not execute a guest instruction or emulate a selected operation.
 */
#define _GNU_SOURCE
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>

#ifndef MLDR_METADATA_32
#define MLDR_METADATA_32 0
#endif

#if MLDR_METADATA_32
#define GEN_32BIT
#define DARLING_EMU_GUEST_I386 1
#define DARLING_EMU_GUEST_PPC 1
#else
#define GEN_64BIT
#define DARLING_EMU_GUEST_ARM64 1
#endif
#include "loader.h"
#include "elfcalls/elfcalls.h"
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-variable"
#pragma GCC diagnostic ignored "-Wsign-compare"
#include "stack.c"
#pragma GCC diagnostic pop

_Static_assert(offsetof(struct elf_calls, memory_written) == 36 * sizeof(void*), "upstream callback index");
_Static_assert(offsetof(struct arm64_elf_calls, guest_hwcap) == 38 * sizeof(void*), "ARM64 callback index");
_Static_assert(offsetof(struct elf_calls, native_fork_with_child_handle) == 39 * sizeof(void*), "native fork index");
_Static_assert(offsetof(struct elf_calls, selected_runtime_root_contract) >= sizeof(struct arm64_elf_calls), "native only");
static unsigned checks, failures;
#define CHECK(value, label) do { ++checks; if (!(value)) { ++failures; \
    printf("FAIL: %s\n", label); } else printf("PASS: %s\n", label); } while (0)

static const char* selected_root(void) { return "/controlled/runtime"; }
void elfcalls_make(struct elf_calls* calls) {
    memset(calls, 0, sizeof(*calls));
    calls->selected_runtime_root_contract = MLDR_SELECTED_RUNTIME_ROOT_CONTRACT;
    calls->selected_runtime_root = selected_root;
}
#if MLDR_METADATA_32
uint32_t emu_elfcalls32_table(const struct elf_calls* calls) { (void)calls; return 0x10000; }
uint32_t emu_elfcalls32_ppc_table(const struct elf_calls* calls) { (void)calls; return 0x10000; }
#else
static struct arm64_elf_calls arm64_table;
uintptr_t emu_arm64_elfcalls(const struct elf_calls* calls) {
    (void)calls; memset(&arm64_table, 0, sizeof(arm64_table));
    return (uintptr_t)&arm64_table;
}
#if defined(__aarch64__)
uintptr_t __darling_arm64_tsd_slot_offset(void) { return 0x10; }
bool __darling_arm64_rseq_cpu_offset(intptr_t* value) { (void)value; return false; }
#endif
#endif

static uintptr_t stack_word(const void* stack, size_t index, bool big_endian) {
#if MLDR_METADATA_32
    uint32_t word; memcpy(&word, (const char*)stack + index * sizeof(word), sizeof(word));
    return big_endian ? __builtin_bswap32(word) : word;
#else
    unsigned long word; (void)big_endian;
    memcpy(&word, (const char*)stack + index * sizeof(word), sizeof(word)); return word;
#endif
}

static bool vector_matches(const void* stack, size_t cursor, bool big_endian,
        char* const* original, size_t count, uintptr_t limit) {
    for (size_t i = 0; i < count; ++i) {
        uintptr_t pointer = stack_word(stack, cursor + i, big_endian);
        /* The guest needs its own stack copy, including each NUL. */
        size_t length = strlen(original[i]) + 1;
        if (pointer < (uintptr_t)stack || pointer >= limit || length > limit - pointer ||
            memcmp((const void*)pointer, original[i], length)) return false;
    }
    return stack_word(stack, cursor + count, big_endian) == 0;
}

static void run_case(bool emulated, bool dylinker, bool big_endian, struct load_results input) {
    const size_t size = 1 << 20;
    void* memory = mmap((void*)0x30000000, size, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (memory == MAP_FAILED || (MLDR_METADATA_32 && (uintptr_t)memory + size > UINT32_MAX)) abort();
    memset(memory, 0xa5, size);
    /* Stack construction relocates strings by rewriting the pointer arrays. */
    char* arguments[input.argc + 1];
    char* environment[input.envc + 1];
    memcpy(arguments, input.argv, sizeof(arguments));
    memcpy(environment, input.envp, sizeof(environment));
    struct load_results lr = {.stack_top = (uintptr_t)memory + size, .stack_map_size = size,
        .argv = arguments, .argc = input.argc, .envp = environment, .envc = input.envc, .kernfd = 19,
        .mh = 0x1234, .has_dylinker = dylinker, .exec_path_is_guest = true,
        .root_path = "/private/runtime", .root_path_length = 16};
#if MLDR_METADATA_32
    lr.cputype = big_endian ? CPU_TYPE_POWERPC : CPU_TYPE_X86;
    lr.emulated_ppc = big_endian; lr.emulated_i386 = !big_endian;
    setup_stack32("/guest/program", &lr);
    size_t expected_size = 37 * sizeof(uint32_t);
    size_t expected_tsd = 0, expected_rseq = 0;
#else
    lr.emulated_arm64 = emulated;
    setup_stack64("/guest/program", &lr);
    size_t expected_size = emulated ? (dylinker ? sizeof(struct arm64_elf_calls) : 0) : sizeof(struct elf_calls);
    size_t expected_tsd = emulated && dylinker, expected_rseq = expected_tsd;
#if defined(__aarch64__)
    expected_tsd = 1; expected_rseq = 0;
#endif
#endif
    const void* stack = (const void*)(uintptr_t)lr.stack_top;
    size_t first = !MLDR_METADATA_32 && emulated && !dylinker ? 0 : 1;
    CHECK(stack_word(stack, first, big_endian) == input.argc, "argument count follows the selected Mach header layout");
    size_t cursor = first + 1;
    CHECK(vector_matches(stack, cursor, big_endian, input.argv, input.argc, (uintptr_t)memory + size),
        "argument order and terminator survive stack construction");
    cursor += input.argc + 1;
    CHECK(vector_matches(stack, cursor, big_endian, input.envp, input.envc, (uintptr_t)memory + size),
        "environment order and terminator survive stack construction");
    cursor += input.envc + 1;
    const size_t expected_count = 4 + !MLDR_METADATA_32 + expected_tsd + expected_rseq;
    size_t nanos = 0, rseq = 0;
    size_t count = 0, sizes = 0, tsds = 0, paths = 0;
    bool size_matches = false, tsd_matches = false;
    uintptr_t pointer;
    while ((pointer = stack_word(stack, cursor++, big_endian)) != 0 && count < 8) {
        const char* value = (const char*)pointer;
        if (pointer < (uintptr_t)memory || pointer >= (uintptr_t)memory + size ||
            !memchr(value, 0, (uintptr_t)memory + size - pointer)) abort();
        if (!strncmp(value, "elf_calls_size=", 15)) {
            ++sizes; size_matches = strtoull(value + 15, NULL, 16) == expected_size;
        }
        if (!strncmp(value, "darling_tsd_slot_offset=", 24)) {
            ++tsds;
#if !MLDR_METADATA_32
            tsd_matches = strtoull(value + 24, NULL, 16) ==
#if defined(__aarch64__)
                0x10;
#else
                EMU_ARM64_TSD_SLOT_OFFSET;
#endif
#endif
        }
        if (!strcmp(value, "executable_path=/guest/program")) ++paths;
        if (!strcmp(value, "MallocNanoZone=1")) ++nanos;
        if (!strncmp(value, "darling_rseq_cpu_offset=", 24)) ++rseq;
        ++count;
    }
    CHECK(pointer == 0 && count == expected_count, "Apple vector is packed and terminates at its selected extent");
    CHECK(sizes == 1 && size_matches, "one size entry describes the actual native or guest callback table");
    CHECK(paths == 1, "guest executable metadata remains independent of the native runtime root");
    CHECK(nanos == !MLDR_METADATA_32 && rseq == expected_rseq, "nano zone and CPU metadata match guest architecture");
    CHECK(tsds == expected_tsd && (!tsds || tsd_matches), "table size and optional TSD strings remain distinct and intact");
    munmap(memory, size);
}

#ifdef DARLING_TEST_PUBLIC_PATH_QUERIES
bool check_retry_stack(size_t argc, char** argv, size_t envc, char** envp) {
    run_case(false, true, false, (struct load_results){.argc = argc, .argv = argv, .envc = envc, .envp = envp});
    return failures == 0;
}
#else
static void run_layouts(struct load_results input) {
#if MLDR_METADATA_32
    run_case(true, true, false, input);
    run_case(true, true, true, input);
#else
    run_case(false, true, false, input);
    run_case(true, true, false, input);
    run_case(true, false, false, input);
#endif
}

int main(void) {
    char* basic_args[] = {"guest", NULL};
    char* basic_env[] = {"KEY=value", NULL};
    char* args[] = {"guest name", "", "two words", "a\tb", "caf\xc3\xa9", NULL};
    char* env[] = {"DUP=one", "EMPTY=", "TEXT=a b", "DUP=two", NULL};
    run_layouts((struct load_results){.argc = 1, .argv = basic_args, .envc = 1, .envp = basic_env});
    run_layouts((struct load_results){.argc = sizeof(args) / sizeof(*args) - 1, .argv = args,
        .envc = sizeof(env) / sizeof(*env) - 1, .envp = env});
    printf("stack metadata checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
#endif
