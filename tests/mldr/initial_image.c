/* SPDX-License-Identifier: GPL-3.0-or-later
 * Public Linux descriptor/seal controls for the private initial-image carrier.
 * These native controls neither execute Mach-O code nor qualify guest startup.
 */
#define _GNU_SOURCE
#include "initial_image.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/memfd.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

static unsigned checks, failures;
#define CHECK(c) do { ++checks; if (!(c)) { ++failures; \
    fprintf(stderr, "FAIL initial image: %s at %d\n", #c, __LINE__); } } while (0)

int main(void)
{
    int fd = 999;
    bool present = true;
    const char* absent[] = {"OTHER=value", NULL};
    CHECK(mldr_initial_image_from_env(absent, &fd, &present) && fd == -1 && !present);
    const char* valid[] = {MLDR_INITIAL_IMAGE_ENV_PREFIX "1:3", NULL};
    CHECK(mldr_initial_image_from_env(valid, &fd, &present) && fd == 3 && present);
    const char* invalid[] = {"", "1", "1:", "1:0", "1:1", "1:2", "1:03",
        "0:3", "2:3", "1:-3", "1:+3", "1:3x", "1:2147483648", "1:9999999999999999"};
    for (size_t index = 0; index < sizeof(invalid) / sizeof(*invalid); ++index) {
        char text[128];
        snprintf(text, sizeof(text), "%s%s", MLDR_INITIAL_IMAGE_ENV_PREFIX, invalid[index]);
        const char* environment[] = {text, NULL};
        fd = 999; present = false;
        CHECK(!mldr_initial_image_from_env(environment, &fd, &present) && fd == 999 && !present);
    }
    const char* duplicate[] = {valid[0], valid[0], NULL};
    CHECK(!mldr_initial_image_from_env(duplicate, &fd, &present) && fd == 999 && !present);
    CHECK(!mldr_initial_image_from_env(NULL, &fd, &present));
    CHECK(mldr_initial_image_validate(-1) == -EBADF);
    CHECK(mldr_initial_image_validate(0) == -EBADF);

    int writer = syscall(SYS_memfd_create, "initial-image-control", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    CHECK(writer >= 3);
    if (writer < 3) return 1;
    const char contents[] = "owned inert image";
    CHECK(write(writer, contents, sizeof(contents)) == sizeof(contents));
    char path[64]; snprintf(path, sizeof(path), "/proc/self/fd/%d", writer);
    int reader = open(path, O_RDONLY | O_CLOEXEC);
    CHECK(reader >= 3);
    if (reader < 3) { close(writer); return 1; }
    CHECK(mldr_initial_image_validate(reader) == -EPERM);
    CHECK(fcntl(writer, F_ADD_SEALS, F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL) == 0);
    CHECK(mldr_initial_image_validate(reader) == 0);
    CHECK(mldr_initial_image_validate(writer) == -EINVAL);
    CHECK(write(writer, contents, 1) == -1 && errno == EPERM);
    CHECK(ftruncate(writer, 0) == -1 && errno == EPERM);
    int alias = fcntl(reader, F_DUPFD_CLOEXEC, 3);
    CHECK(alias >= 3 && mldr_initial_image_validate(alias) == 0);
    CHECK(close(reader) == 0 && mldr_initial_image_validate(reader) == -EBADF);
    CHECK(mldr_initial_image_validate(alias) == 0);
    CHECK(close(alias) == 0 && close(writer) == 0);
    printf("initial image checks=%u failures=%u\n", checks, failures);
    return failures != 0;
}
