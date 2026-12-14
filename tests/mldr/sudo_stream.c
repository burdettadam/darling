/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Read only inherited synthetic input. Match the upstream parseln_test format. */
#include <config.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sudo_compat.h>
#include <sudo_util.h>

int main(void)
{
    int fd = dup(STDIN_FILENO);
    if (fd < 0 || fcntl(fd, F_SETFD, FD_CLOEXEC) < 0)
        return 1;
    FILE *input = fdopen(fd, "r");
    if (!input || fcntl(fd, F_GETFD) != FD_CLOEXEC)
        return 2;

    unsigned int lineno = 0;
    size_t size = 0;
    char *line = NULL;
    while (sudo_parseln(&line, &size, &lineno, input, 0) != -1) {
        if (printf("%6u\t%s\n", lineno, line) < 0)
            break;
    }
    free(line);
    int read_error = ferror(input);
    int eof = feof(input);
    if (fclose(input) != 0 || ferror(stdout) || fflush(stdout) != 0)
        return 3;
    if (fcntl(fd, F_GETFD) != -1 || errno != EBADF || fcntl(STDIN_FILENO, F_GETFD) < 0)
        return 4;
    if (read_error && !eof)
        return 5;
    return eof && !read_error ? 0 : 6;
}
