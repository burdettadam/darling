/* Synthetic XAR round trip using the public libarchive API. */
#include <archive.h>
#include <archive_entry.h>
#include <stdio.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "failed at line %d: %s\n", __LINE__, #expr); \
    goto done; } } while (0)

static int roundtrip(const char *codec)
{
    static const char *names[] = {"PackageInfo", "component.pkg/Payload"};
    static const char *contents[] = {"<pkg-info/>", "synthetic payload data"};
    unsigned char buffer[65536];
    size_t used = 0;
    int ok = 0;
    struct archive *w = archive_write_new(), *r = archive_read_new();
    struct archive_entry *entry = NULL, *item;
    CHECK(w && r);
    CHECK(archive_write_set_format_xar(w) == ARCHIVE_OK);
    CHECK(archive_write_set_format_option(w, "xar", "compression", codec) == ARCHIVE_OK);
    CHECK(archive_write_open_memory(w, buffer, sizeof(buffer), &used) == ARCHIVE_OK);
    for (int i = 0; i < 2; ++i) {
        size_t len = strlen(contents[i]);
        entry = archive_entry_new();
        CHECK(entry);
        archive_entry_set_pathname(entry, names[i]);
        archive_entry_set_mode(entry, AE_IFREG | (i ? 0755 : 0644));
        archive_entry_set_size(entry, len);
        CHECK(archive_write_header(w, entry) == ARCHIVE_OK);
        CHECK(archive_write_data(w, contents[i], len) == (la_ssize_t)len);
        CHECK(archive_write_finish_entry(w) == ARCHIVE_OK);
        archive_entry_free(entry);
        entry = NULL;
    }
    CHECK(archive_write_close(w) == ARCHIVE_OK);
    CHECK(used >= 28 && memcmp(buffer, "xar!", 4) == 0);
    CHECK(archive_read_support_format_xar(r) == ARCHIVE_OK);
    CHECK(archive_read_open_memory(r, buffer, used) == ARCHIVE_OK);
    int status, seen = 0;
    while ((status = archive_read_next_header(r, &item)) == ARCHIVE_OK) {
        if (archive_entry_filetype(item) == AE_IFDIR) continue;
        const char *name = archive_entry_pathname(item);
        CHECK(name && archive_entry_filetype(item) == AE_IFREG);
        int i = strcmp(name, names[0]) != 0;
        CHECK(!strcmp(name, names[i]) && !(seen & (1 << i)));
        CHECK(archive_entry_perm(item) == (i ? 0755 : 0644));
        size_t total = 0, length = strlen(contents[i]), count;
        const void *block;
        la_int64_t offset;
        int rc;
        while ((rc = archive_read_data_block(r, &block, &count, &offset)) == ARCHIVE_OK) {
            CHECK(offset == (la_int64_t)total && count && count <= length - total);
            CHECK(!memcmp(block, contents[i] + total, count));
            total += count;
        }
        CHECK(rc == ARCHIVE_EOF && total == length);
        seen |= 1 << i;
    }
    CHECK(status == ARCHIVE_EOF && seen == 3);
    CHECK(archive_read_close(r) == ARCHIVE_OK);
    ok = 1;
done:
    if (entry) archive_entry_free(entry);
    if (w) archive_write_free(w);
    if (r) archive_read_free(r);
    return ok;
}

/* Compare the native xar output with the original files, without extracting. */
static int compare_package(const char *path)
{
    struct archive *r = archive_read_new();
    struct archive_entry *entry;
    FILE *source = NULL;
    int ok = 0, status, seen = 0;
    CHECK(r && archive_read_support_format_xar(r) == ARCHIVE_OK);
    CHECK(archive_read_open_filename(r, path, 65536) == ARCHIVE_OK);
    while ((status = archive_read_next_header(r, &entry)) == ARCHIVE_OK) {
        const char *name = archive_entry_pathname(entry);
        CHECK(name && archive_entry_filetype(entry) == AE_IFREG);
        int bit = !strcmp(name, "PackageInfo") ? 1 : !strcmp(name, "Payload") ? 2 : 0;
        CHECK(bit && !(seen & bit));
        source = fopen(bit == 1 ? "PackageInfo" : "Payload", "rb");
        CHECK(source);
        const void *block;
        size_t size;
        la_int64_t offset, total = 0;
        int rc;
        while ((rc = archive_read_data_block(r, &block, &size, &offset)) == ARCHIVE_OK) {
            CHECK(offset == total && size > 0);
            const unsigned char *bytes = block;
            while (size) {
                unsigned char original[8192];
                size_t n = size < sizeof(original) ? size : sizeof(original);
                CHECK(fread(original, 1, n, source) == n && !memcmp(bytes, original, n));
                total += n;
                bytes += n;
                size -= n;
            }
        }
        CHECK(rc == ARCHIVE_EOF && total == archive_entry_size(entry));
        CHECK(fgetc(source) == EOF && !ferror(source));
        fclose(source);
        source = NULL;
        seen |= bit;
    }
    CHECK(status == ARCHIVE_EOF && seen == 3 && archive_read_close(r) == ARCHIVE_OK);
    ok = 1;
done:
    if (source) fclose(source);
    if (r) archive_read_free(r);
    return ok;
}

int main(int argc, char **argv)
{
    printf("%s\n", archive_version_string());
#ifdef DARLING_ARCHIVE_CANDIDATE
    if (archive_version_number() != 3008011) return 1;
#endif
    if (argc == 2) return !compare_package(argv[1]);
    if (argc != 1) return 2;
    return !(roundtrip("none") && roundtrip("gzip") && roundtrip("bzip2"));
}
