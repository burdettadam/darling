/* Compile/link probe for libutil.h and the existing guest PTY entry point. */
#include <libutil.h>
#include <unistd.h>

int main(void)
{
    int master, slave;

    if (openpty(&master, &slave, 0, 0, 0) == -1)
        return 1;
    close(master);
    close(slave);
    return 0;
}
