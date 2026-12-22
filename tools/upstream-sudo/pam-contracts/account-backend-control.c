/* Compile the actual private backend against deterministic, in-memory test doubles.
 * No system password database, PAM configuration or host credentials are used. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <pwd.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>
static const char *fixture;
static int lookup_status, retries, comparisons, computations;
static int lookup(const char *name, struct passwd *pw, char *buf, size_t size, struct passwd **out) {
    (void)name;
    *out = NULL;
    if (lookup_status) return lookup_status;
    if (retries) { --retries; return ERANGE; }
    if (fixture) {
        snprintf(buf, size, "%s", fixture);
        pw->pw_passwd = buf;
        *out = pw;
    }
    return 0;
}
static char *compute(const char *input, const char *setting) {
    ++computations;
    (void)setting;
    if (!strcmp(input, "error")) return NULL;
    return !strcmp(input, "match") ? "fixture-a" : "fixture-b";
}
static int compare(const void *a, const void *b, size_t size) {
    ++comparisons;
    return memcmp(a,b,size);
}
#define getpwnam_r lookup
#define crypt compute
#define timingsafe_bcmp compare
#include "../../../src/frameworks/OpenDirectory/CFOpenDirectory/src/od_account_verify.h"

int main(void) {
    const char *absent[] = {NULL, "", "*", "*locked", "!disabled"};
    for (size_t i=0; i<sizeof(absent)/sizeof(*absent); ++i) {
        fixture = absent[i];
        bool present = true;
        if (verifyAgainstAccountEx("fixture","match",&present) || present || computations) return 1;
    }
    fixture = "fixture-a";
    lookup_status = EIO;
    if (verifyAgainstAccount("fixture","match") || computations) return 2;
    lookup_status = ERANGE;
    if (verifyAgainstAccount("fixture","match") || computations) return 3;
    lookup_status = 0;
    retries = 2;
    bool present = false;
    if (!verifyAgainstAccountEx("fixture","match",&present) || !present || retries) return 4;
    if (verifyAgainstAccount("fixture","different") || verifyAgainstAccount("fixture","error")) return 5;
    return computations == 3 && comparisons == 2 ? 0 : 6;
}
