/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exercise the openpty and sudo_term_copy calls on two private terminals.
 * No command, controlling terminal, account lookup or ownership change. */
#include <config.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
#ifdef __linux__
# include <pty.h>
#else
# include <libutil.h>
#endif
#include <sudo_compat.h>
#include <sudo_util.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "FAIL line %d, %s\n", __LINE__, #expr); \
    return 1; \
} } while (0)

int main(void)
{
    int master, source, leader, follower;
    char first[PATH_MAX] = {0}, second[PATH_MAX] = {0};
    struct termios from, to, observed;
    struct winsize size = { .ws_row = 37, .ws_col = 103 }, window = { .ws_row = 24, .ws_col = 80 };

    CHECK(openpty(&master, &source, first, NULL, NULL) == 0);
    CHECK(openpty(&leader, &follower, second, NULL, NULL) == 0);
    CHECK(first[0] && second[0] && strcmp(first, second) != 0);
    CHECK(tcgetattr(source, &from) == 0 && tcgetattr(follower, &to) == 0);
    from.c_lflag |= ECHO;
    from.c_cc[VERASE] = 8;
    to.c_lflag &= ~ECHO;
    to.c_cc[VERASE] = 127;
    CHECK(cfsetispeed(&from, B19200) == 0 && cfsetospeed(&from, B19200) == 0);
    CHECK(cfsetispeed(&to, B9600) == 0 && cfsetospeed(&to, B9600) == 0);
    CHECK(tcsetattr(source, TCSANOW, &from) == 0 && tcsetattr(follower, TCSANOW, &to) == 0);
    CHECK(ioctl(source, TIOCSWINSZ, &size) == 0);
    CHECK(ioctl(follower, TIOCSWINSZ, &window) == 0);
    CHECK(tcgetattr(source, &observed) == 0);
    CHECK(cfgetospeed(&observed) == B19200 && cfgetispeed(&observed) == B19200);
    CHECK(tcgetattr(follower, &observed) == 0);
    CHECK(cfgetospeed(&observed) == B9600 && cfgetispeed(&observed) == B9600);
    CHECK(!(observed.c_lflag & ECHO) && observed.c_cc[VERASE] == 127);

    CHECK(sudo_term_copy(source, leader));
    CHECK(tcgetattr(follower, &observed) == 0);
    CHECK((observed.c_lflag & ECHO) && observed.c_cc[VERASE] == 8);
    CHECK(ioctl(follower, TIOCGWINSZ, &window) == 0);
    CHECK(window.ws_row == size.ws_row && window.ws_col == size.ws_col);
#if defined(TCSASOFT) && TCSASOFT
    CHECK(cfgetospeed(&observed) == B9600 && cfgetispeed(&observed) == B9600);
#endif
    CHECK(close(follower) == 0 && close(leader) == 0);
    CHECK(close(source) == 0 && close(master) == 0);
    puts("PASS sudo terminal copy between two openpty pairs");
    return 0;
}
