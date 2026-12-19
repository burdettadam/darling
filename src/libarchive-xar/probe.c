/* Synthetic XAR v1 fixtures, built from the public XAR header and TOC format. */
#include <archive.h>
#include <archive_entry.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <zlib.h>

static const char payload[] = "guest archive test\n";

static void put64(unsigned char *p, uint64_t value)
{
    for (int i = 7; i >= 0; --i) {
        p[i] = (unsigned char)value;
        value >>= 8;
    }
}

static size_t fixture(unsigned char *out, int compressed)
{
    unsigned char data[128];
    uLongf length = sizeof(data);
    size_t size = sizeof(payload) - 1;
    if (compressed) {
        if (compress(data, &length, (const Bytef *)payload, size) != Z_OK)
            return 0;
    } else {
        memcpy(data, payload, size);
        length = size;
    }

    char xml[512];
    int n = snprintf(xml, sizeof(xml),
        "<?xml version=\"1.0\"?><xar><toc><file id=\"1\">"
        "<name>example</name><type>file</type><data>"
        "<length>%lu</length><offset>0</offset><size>%zu</size>"
        "<encoding style=\"application/%s\"/></data></file></toc></xar>",
        (unsigned long)length, size, compressed ? "x-gzip" : "octet-stream");
    if (n <= 0 || (size_t)n >= sizeof(xml))
        return 0;
    /* 28-byte big-endian header, version 1, no TOC checksum. */
    memcpy(out, "xar!\0\034\0\001", 8);
    uLongf toc = 768;
    if (compress(out + 28, &toc, (const Bytef *)xml, n) != Z_OK)
        return 0;
    put64(out + 8, toc);
    put64(out + 16, n);
    memset(out + 24, 0, 4);
    memcpy(out + 28 + toc, data, length);
    return 28 + toc + length;
}

static int check(const unsigned char *bytes, size_t length, int malformed)
{
    struct archive *a = archive_read_new();
    struct archive_entry *entry;
    char buf[sizeof(payload)];
    int ok = 0;
    if (!a)
        return 0;
    if (archive_read_support_format_xar(a) != ARCHIVE_OK)
        goto done;
    int rc = archive_read_open_memory(a, bytes, length);
    if (rc == ARCHIVE_OK)
        rc = archive_read_next_header(a, &entry);
    if (malformed) {
        ok = rc == ARCHIVE_FATAL || rc == ARCHIVE_FAILED;
        goto done;
    }
    if (rc != ARCHIVE_OK || archive_format(a) != ARCHIVE_FORMAT_XAR ||
        !archive_entry_pathname(entry) || strcmp(archive_entry_pathname(entry), "example") ||
        archive_entry_size(entry) != sizeof(payload) - 1)
        goto done;
    ok = archive_read_data(a, buf, sizeof(buf)) == sizeof(payload) - 1 &&
        !memcmp(buf, payload, sizeof(payload) - 1) &&
        archive_read_data(a, buf, sizeof(buf)) == 0 &&
        archive_read_next_header(a, &entry) == ARCHIVE_EOF;
done:
    if (!ok && archive_error_string(a))
        fprintf(stderr, "%s\n", archive_error_string(a));
    return archive_read_free(a) == ARCHIVE_OK && ok;
}

int check_package(const char *path);

int main(int argc, char **argv)
{
    unsigned char bytes[1024];
    printf("%s\n", archive_version_string());
#ifdef EXPECTED_ARCHIVE_VERSION
    if (archive_version_number() != EXPECTED_ARCHIVE_VERSION)
        return 1;
#endif
    for (int compressed = 0; compressed <= 1; ++compressed) {
        size_t length = fixture(bytes, compressed);
        if (!length || !check(bytes, length, 0))
            return 1;
        if (!check(bytes, 30, 1)) /* incomplete compressed TOC */
            return 1;
        bytes[0] = '!';
        if (!check(bytes, length, 1))
            return 1;
    }
    if (argc > 2 || (argc == 2 && !check_package(argv[1])))
        return 1;
    if (argc == 2)
        puts("PASS: nested paths, modes, deflate and bzip2 members with inner gzip");
    puts("PASS: stored and compressed XAR entries, invalid magic and truncated TOC rejected");
    return 0;
}
