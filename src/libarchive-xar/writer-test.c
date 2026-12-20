/* Round-trip a synthetic member with the selected guest library. */
#include <archive.h>
#include <archive_entry.h>
#include <stdio.h>
#include <string.h>

static const char payload[] = "Burdettie XAR fixture\n";

static int create(const char *path, const char *codec, const char *digest)
{
    struct archive *out = archive_write_new();
    struct archive_entry *e = archive_entry_new();
    int ok = 0;
    if (!out || !e)
        goto done;
    archive_entry_set_pathname(e, "sample");
    archive_entry_set_filetype(e, AE_IFREG);
    archive_entry_set_perm(e, 0640);
    archive_entry_set_size(e, sizeof(payload) - 1);
    archive_entry_set_mtime(e, 1600000000, 0);
    if (archive_write_set_format_xar(out) != ARCHIVE_OK ||
        archive_write_set_format_option(out, "xar", "compression", codec) != ARCHIVE_OK ||
        archive_write_set_format_option(out, "xar", "toc-checksum", digest) != ARCHIVE_OK ||
        archive_write_set_format_option(out, "xar", "checksum", digest) != ARCHIVE_OK ||
        archive_write_open_filename(out, path) != ARCHIVE_OK ||
        archive_write_header(out, e) != ARCHIVE_OK ||
        archive_write_data(out, payload, sizeof(payload) - 1) != sizeof(payload) - 1 ||
        archive_write_finish_entry(out) != ARCHIVE_OK ||
        archive_write_close(out) != ARCHIVE_OK) {
        const char *error = archive_error_string(out);
        fprintf(stderr, "XAR writer failed for %s/%s: %s\n", codec, digest, error ? error : path);
        goto done;
    }
    ok = 1;
done:
    archive_entry_free(e);
    return archive_write_free(out) == ARCHIVE_OK && ok;
}

static int check(const char *path)
{
    struct archive *in = archive_read_new();
    struct archive_entry *e;
    char data[sizeof(payload)];
    int ok = in && archive_read_support_format_xar(in) == ARCHIVE_OK &&
        archive_read_open_filename(in, path, 512) == ARCHIVE_OK &&
        archive_read_next_header(in, &e) == ARCHIVE_OK &&
        archive_entry_pathname(e) && !strcmp("sample", archive_entry_pathname(e)) &&
        archive_entry_filetype(e) == AE_IFREG && archive_entry_perm(e) == 0640 &&
        archive_entry_size(e) == sizeof(payload) - 1 &&
        archive_entry_mtime(e) == 1600000000 &&
        archive_read_data(in, data, sizeof(data)) == sizeof(payload) - 1 &&
        !memcmp(data, payload, sizeof(payload) - 1) &&
        archive_read_data(in, data, sizeof(data)) == 0 &&
        archive_read_next_header(in, &e) == ARCHIVE_EOF;
    if (!ok)
        fprintf(stderr, "XAR readback failed for %s\n", path);
    return archive_read_free(in) == ARCHIVE_OK && ok;
}

int main(int argc, char **argv)
{
    if (argc == 2)
        return !check(argv[1]);
    if (argc != 4)
        return 2;
    return !(create(argv[1], argv[2], argv[3]) && check(argv[1]));
}
