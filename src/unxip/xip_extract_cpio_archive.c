/*
 * Darling XIP payload reader using the shared libarchive backend.
 * This implementation uses the public libarchive API and does not implement
 * PBZX framing, XZ decompression, or XAR parsing itself.
 */
#include <archive.h>
#include <archive_entry.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>

struct content_reader {
    struct archive *xar;
    unsigned char buffer[65536];
    uint64_t expected;
    uint64_t read;
};

static la_ssize_t read_content(struct archive *a, void *opaque, const void **buffer)
{
    struct content_reader *r = opaque;
    la_ssize_t n = archive_read_data(r->xar, r->buffer, sizeof(r->buffer));
    *buffer = r->buffer;
    if (n < 0 || (uint64_t)n > r->expected - r->read ||
        (n == 0 && r->read != r->expected)) {
        archive_set_error(a, EIO, "Incomplete or invalid XAR Content");
        return -1;
    }
    r->read += (uint64_t)n;
    return n;
}

static int decode_content(struct archive *xar, uint64_t length, FILE *out)
{
    struct archive *a = archive_read_new();
    struct archive_entry *entry;
    struct content_reader input = { .xar = xar, .expected = length };
    unsigned char buf[65536];
    la_ssize_t n;
    int result = -1;
    if (!a || archive_read_support_format_raw(a) != ARCHIVE_OK ||
        archive_read_append_filter(a, ARCHIVE_FILTER_PBZX) != ARCHIVE_OK ||
        archive_read_open(a, &input, NULL, read_content, NULL) != ARCHIVE_OK ||
        archive_read_next_header(a, &entry) != ARCHIVE_OK)
        goto done;
    while ((n = archive_read_data(a, buf, sizeof(buf))) > 0) {
        if (fwrite(buf, 1, (size_t)n, out) != (size_t)n)
            goto done;
    }
    if (n == 0 && input.read == input.expected &&
        archive_read_next_header(a, &entry) == ARCHIVE_EOF &&
        archive_read_close(a) == ARCHIVE_OK)
        result = 0;
done:
    if (result && a && archive_error_string(a))
        fprintf(stderr, "PBZX: %s\n", archive_error_string(a));
    if (a && archive_read_free(a) != ARCHIVE_OK)
        result = -1;
    return result;
}

int main(int argc, char **argv)
{
    struct archive *xar = NULL;
    struct archive_entry *entry;
    FILE *decoded = NULL;
    unsigned char buf[65536];
    int seen = 0, rc, result = 1;
    size_t n;
    if (argc != 2) {
        fprintf(stderr, "Usage: xip_extract_cpio FILE\n");
        return 1;
    }
    xar = archive_read_new();
    if (!xar || archive_read_support_filter_none(xar) != ARCHIVE_OK ||
        archive_read_support_format_xar(xar) != ARCHIVE_OK ||
        archive_read_open_filename(xar, argv[1], 65536) != ARCHIVE_OK)
        goto done;
    /* Do not emit a valid prefix of a malformed or ambiguous XIP to cpio. */
    decoded = tmpfile();
    if (!decoded)
        goto done;
    while ((rc = archive_read_next_header(xar, &entry)) == ARCHIVE_OK) {
        const char *path = archive_entry_pathname(entry);
        if (path && strcmp(path, "Content") == 0) {
            if (seen++ || archive_entry_filetype(entry) != AE_IFREG ||
                !archive_entry_size_is_set(entry) || archive_entry_size(entry) < 0 ||
                decode_content(xar, (uint64_t)archive_entry_size(entry), decoded) != 0)
                goto done;
        } else if (archive_read_data_skip(xar) != ARCHIVE_OK)
            goto done;
    }
    if (rc != ARCHIVE_EOF || seen != 1 || archive_read_close(xar) != ARCHIVE_OK ||
        fflush(decoded) || fseek(decoded, 0, SEEK_SET))
        goto done;
    while ((n = fread(buf, 1, sizeof(buf), decoded)) > 0) {
        if (fwrite(buf, 1, n, stdout) != n)
            goto done;
    }
    if (!ferror(decoded) && fflush(stdout) == 0)
        result = 0;
done:
    if (result)
        fprintf(stderr, "XIP payload extraction failed%s%s\n",
            xar && archive_error_string(xar) ? ": " : "",
            xar && archive_error_string(xar) ? archive_error_string(xar) : "");
    if (decoded)
        fclose(decoded);
    if (xar)
        archive_read_free(xar);
    return result;
}
