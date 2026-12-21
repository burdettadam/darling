#include <archive.h>
#include <archive_entry.h>
#include <stdio.h>
#include <string.h>
#include <zlib.h>

/* Check the inner gzip stream independently of the outer XAR decoder. */
static int check_gzip(unsigned char *bytes, size_t size)
{
    unsigned char block[256];
    z_stream z = {0};
    z.next_in = bytes;
    z.avail_in = (uInt)size;
    if (inflateInit2(&z, MAX_WBITS + 16) != Z_OK)
        return 0;
    int rc;
    do {
        z.next_out = block;
        z.avail_out = sizeof(block);
        rc = inflate(&z, Z_NO_FLUSH);
        size_t used = sizeof(block) - z.avail_out;
        for (size_t i = 0; i < used; ++i) {
            if (block[i] != (unsigned char)(z.total_out - used + i)) {
                inflateEnd(&z);
                return 0;
            }
        }
    } while (rc == Z_OK && z.total_out <= 131072);
    int ok = rc == Z_STREAM_END && z.total_out == 131072 && !z.avail_in;
    return inflateEnd(&z) == Z_OK && ok;
}

static int read_package(const char *path, int blocks)
{
    struct archive *a = archive_read_new();
    struct archive_entry *entry;
    unsigned seen = 0;
    int ok = 0, rc;
    if (!a)
        return 0;
    if (archive_read_support_format_xar(a) != ARCHIVE_OK ||
        archive_read_open_filename(a, path, 4096) != ARCHIVE_OK)
        goto done;
    while ((rc = archive_read_next_header(a, &entry)) == ARCHIVE_OK) {
        const char *name = archive_entry_pathname(entry);
        if (!name)
            goto done;
        if (archive_entry_filetype(entry) == AE_IFDIR &&
            (!strcmp(name, "Contents") || !strcmp(name, "Contents/")))
            continue;
        if (archive_entry_filetype(entry) != AE_IFREG)
            goto done;
        unsigned bit, mode;
        if (!strcmp(name, "PackageInfo")) {
            bit = 1;
            mode = 0644;
        } else if (!strcmp(name, "Contents/Payload")) {
            bit = 2;
            mode = 0640;
        } else if (!strcmp(name, "Contents/Scripts")) {
            bit = 4;
            mode = 0750;
        } else {
            goto done;
        }
        if ((seen & bit) || archive_entry_perm(entry) != mode)
            goto done;
        unsigned char data[2048];
        size_t used = 0;
        for (;;) {
            if (blocks) {
                const void *chunk;
                size_t count;
                la_int64_t offset;
                int status = archive_read_data_block(a, &chunk, &count, &offset);
                if (status == ARCHIVE_EOF)
                    break;
                if (status != ARCHIVE_OK || offset != (la_int64_t)used ||
                    !count || count > sizeof(data) - used)
                    goto done;
                memcpy(data + used, chunk, count);
                used += count;
            } else {
                if (sizeof(data) - used < 31)
                    goto done;
                la_ssize_t n = archive_read_data(a, data + used, 31);
                if (n < 0)
                    goto done;
                if (!n)
                    break;
                used += n;
            }
        }
        if (archive_entry_size(entry) != (la_int64_t)used) {
            fprintf(stderr, "%s: expected %lld, got %zu (%s)\n", name,
                    (long long)archive_entry_size(entry), used, blocks ? "blocks" : "stream");
            goto done;
        }
        if (bit == 1 ? (used != 11 || memcmp(data, "<pkg-info/>", 11)) :
                       !check_gzip(data, used))
            goto done;
        seen |= bit;
    }
    ok = rc == ARCHIVE_EOF && seen == 7;
done:
    if (!ok)
        fprintf(stderr, "Nested XAR check failed after mask %u: %s\n", seen,
                archive_error_string(a) ? archive_error_string(a) : "fixture mismatch");
    return archive_read_free(a) == ARCHIVE_OK && ok;
}

int check_package(const char *path)
{
    if (!read_package(path, 1))
        return 0;
    puts("PASS: contiguous XAR data blocks");
    return read_package(path, 0);
}
