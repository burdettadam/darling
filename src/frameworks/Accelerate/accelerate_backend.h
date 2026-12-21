// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef DARLING_ACCELERATE_GUEST_BACKEND_H
#define DARLING_ACCELERATE_GUEST_BACKEND_H
#if defined(DARLING_ACCELERATE_BACKENDS) && defined(__x86_64__)
#include "backend.h"
#include <pthread.h>
#ifdef __APPLE__
#include <elfcalls.h>
extern struct elf_calls *_elfcalls;
#else
#include <dlfcn.h>
#endif
static void *da_handle;
static pthread_once_t da_once = PTHREAD_ONCE_INIT;
static void da_open(void) {
#ifdef __APPLE__
    da_handle = ELFCALL(_elfcalls, dlopen)("libdarling-accelerate.so");
#else
    da_handle = dlopen("libdarling-accelerate.so", RTLD_NOW | RTLD_LOCAL);
#endif
}
static inline void *da_lookup(const char *name) {
#ifdef __APPLE__
    if (!_elfcalls || !_elfcalls->dlopen || !_elfcalls->dlsym) return NULL;
#endif
    pthread_once(&da_once, da_open);
    if (!da_handle) return NULL;
#ifdef __APPLE__
    return ELFCALLS_SIGN(ELFCALL(_elfcalls, dlsym)(da_handle, name));
#else
    return dlsym(da_handle, name);
#endif
}
#define DA_TRY(name, ...) ({ __typeof__(&da_##name) fn = (__typeof__(&da_##name))da_lookup("da_" #name); fn ? fn(__VA_ARGS__) : 0; })
#else
#define DA_TRY(name, ...) 0
#endif
#endif
