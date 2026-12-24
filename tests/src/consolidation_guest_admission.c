/* SPDX-License-Identifier: GPL-3.0-or-later
 * A synthetic ordinary-user smoke test: isolate guest admission from framework
 * behavior using no private API, set-ID binary or credential mutation.
 */
#include <stdio.h>
#include <unistd.h>

int main(void) {
#if defined(__i386__) && !defined(__LP64__)
    const char* architecture = "i386";
#elif defined(__x86_64__) && defined(__LP64__)
    const char* architecture = "x86_64";
#else
#error unsupported qualification architecture
#endif
    if (getuid() == 0 || getuid() != geteuid() || getgid() != getegid()) {
        fputs("FAIL: ordinary guest admission changed identity\n", stderr);
        return 1;
    }
    printf("PASS: %s ordinary guest admission\n", architecture);
    return 0;
}
