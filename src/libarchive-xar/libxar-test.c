/* Public libxar contract used by PackageKit and xip_extract_cpio.
 * The callback transports opaque fixture bytes. It makes no trust decision. */
#include <xar/xar.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "libxar check failed at line %d: %s\n", __LINE__, #expr); return 1; \
} } while (0)

static char payload[] = "Burdettie XAR fixture\n";
static const uint8_t marker[] = {0x74, 0x65, 0x73, 0x74};

static int32_t capture(xar_signature_t signature, void *context, uint8_t *data,
    uint32_t length, uint8_t **result, uint32_t *size)
{
    if (!signature || !data || length != 32)
        return -1;
    memcpy(context, data, length);
    *size = sizeof(marker);
    *result = malloc(*size);
    if (!*result)
        return -1;
    memcpy(*result, marker, *size);
    return 0;
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    uint8_t captured[32] = {0};
    xar_t output = xar_open(argv[1], WRITE);
    CHECK(output);
    CHECK(xar_opt_set(output, XAR_OPT_TOCCKSUM, XAR_OPT_VAL_SHA256) == 0);
    CHECK(xar_opt_set(output, XAR_OPT_FILECKSUM, XAR_OPT_VAL_SHA256) == 0);
    CHECK(xar_opt_set(output, XAR_OPT_COMPRESSION, XAR_OPT_VAL_GZIP) == 0);
    xar_signature_t signature = xar_signature_new(output, "fixture", sizeof(marker), capture, captured);
    CHECK(signature);
    CHECK(xar_signature_add_x509certificate(signature, marker, sizeof(marker)) == 0);
    xar_subdoc_t doc = xar_subdoc_new(output, "fixture");
    CHECK(doc && xar_subdoc_prop_set(doc, "note", "example") == 0);
    CHECK(xar_add_frombuffer(output, NULL, "Content", payload, sizeof(payload) - 1));
    CHECK(xar_close(output) == 0);

    xar_t input = xar_open_digest_verify(argv[1], READ, captured, sizeof(captured));
    CHECK(input && xar_get_toc_checksum_type(input) == XAR_CKSUM_SHA256);
    size_t size = 0;
    void *digest = xar_get_toc_checksum(input, &size);
    CHECK(digest && size == sizeof(captured) && !memcmp(digest, captured, size));
    free(digest);
    signature = xar_signature_first(input);
    CHECK(signature && !strcmp(xar_signature_type(signature), "fixture"));
    CHECK(!xar_signature_next(signature));
    CHECK(xar_signature_get_x509certificate_count(signature) == 1);
    const uint8_t *cert = NULL;
    uint32_t length = 0, signed_size = 0;
    CHECK(!xar_signature_get_x509certificate_data(signature, 0, &cert, &length));
    CHECK(cert && length == sizeof(marker) && !memcmp(cert, marker, length));
    uint8_t *original = NULL, *opaque = NULL;
    off_t offset = -1;
    CHECK(!xar_signature_copy_signed_data(signature, &original, &length, &opaque, &signed_size, &offset));
    CHECK(original && length == sizeof(captured) && !memcmp(original, captured, length));
    CHECK(opaque && signed_size == sizeof(marker) && !memcmp(opaque, marker, signed_size) && offset >= 0);
    free(original);
    free(opaque);
    doc = xar_subdoc_first(input);
    const char *value = NULL;
    CHECK(doc && !strcmp(xar_subdoc_name(doc), "fixture") && !xar_subdoc_next(doc));
    CHECK(!xar_subdoc_prop_get(doc, "note", &value) && value && !strcmp(value, "example"));

    xar_iter_t iter = xar_iter_new();
    CHECK(iter);
    xar_file_t file = xar_file_first(input, iter);
    CHECK(file && !xar_file_next(iter));
    xar_iter_free(iter);
    char *name = xar_get_path(file);
    CHECK(name && !strcmp(name, "Content"));
    free(name);
    CHECK(!xar_prop_get(file, "type", &value) && !strcmp(value, "file"));
    CHECK(!xar_prop_get(file, "data/size", &value) && !strcmp(value, "22"));
    CHECK(xar_prop_get(file, "missing", &value) != 0);
    CHECK(xar_verify(input, file) == 0);
    char *bytes = NULL;
    CHECK(!xar_extract_tobuffersz(input, file, &bytes, &size));
    CHECK(bytes && size == sizeof(payload) - 1 && !memcmp(bytes, payload, size));
    free(bytes);
    xar_stream stream = {0};
    char buffer[sizeof(payload)] = {0};
    CHECK(xar_extract_tostream_init(input, file, &stream) == XAR_STREAM_OK);
    while (stream.total_out < size) {
        size_t before = stream.total_out;
        stream.next_out = buffer + before;
        stream.avail_out = size - before > 3 ? 3 : size - before;
        CHECK(xar_extract_tostream(&stream) == XAR_STREAM_OK);
        CHECK(stream.total_out > before && stream.total_out <= size);
    }
    CHECK(!memcmp(buffer, payload, size));
    CHECK(xar_extract_tostream_end(&stream) == XAR_STREAM_OK);
    CHECK(!xar_close(input));
    captured[0] ^= 1;
    CHECK(!xar_open_digest_verify(argv[1], READ, captured, sizeof(captured)));
    puts("PASS: libxar metadata, callback bytes, digest checks, iteration, verification and streaming");
    return 0;
}
