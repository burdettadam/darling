// Qualify util-linux libmount against the actual kernel mount table; no guest
// identity or synthetic device allocation is inferred from this test.
#define _GNU_SOURCE
#include <libmount/libmount.h>
#include <stdio.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

int main(void)
{
    struct libmnt_table *table = mnt_new_table();
    if (!table) return 1;
    int result = 1;
    if (mnt_table_parse_file(table, "/proc/self/mountinfo") != 0) goto done;
    struct libmnt_fs *fs = mnt_table_find_target(table, "/", MNT_ITER_BACKWARD);
    struct stat st;
    if (!fs || stat("/", &st) != 0 || mnt_fs_get_id(fs) <= 0 ||
        mnt_fs_get_devno(fs) != st.st_dev) goto done;
    printf("PASS: real root mount ID %d and device %u:%u match Linux VFS\n",
        mnt_fs_get_id(fs), major(st.st_dev), minor(st.st_dev));
    result = 0;
done:
    mnt_free_table(table);
    return result;
}
