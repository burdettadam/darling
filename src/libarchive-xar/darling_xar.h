/* Private to the pinned format. The caller owns the callbacks and their
 * context until archive_*_free. A nonzero callback result fails the job. */
#ifndef DARLING_XAR_H
#define DARLING_XAR_H
#include <archive.h>
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
struct darling_xar_reader {
    void *context;
    int (*verified)(void *, uint64_t, uint64_t, uint32_t, const void *, size_t);
    int (*start)(void *, const char *, const char **);
    int (*text)(void *, const char *, size_t);
    int (*end)(void *, const char *);
};

/* Pass the existing xmlTextWriter through the TOC callbacks. Reserve the
 * signature space before writing entries. Only the final digest is signed. */
struct darling_xar_writer {
    void *context;
    int (*subdocs)(void *, void *);
    int (*toc)(void *, void *, size_t);
    int (*member)(void *, void *, struct archive_entry *);
    int (*sign)(void *, const unsigned char *, size_t, unsigned char *, size_t);
    size_t reserved;
    const char *compression;
    int (*include_property)(void *, const char *);
    int (*reuse)(int, uint64_t, uint64_t, uint64_t);
    int link_same;
    int (*data)(void *, void *, const char *);
};
__attribute__((visibility("default")))
int darling_xar_read_format(struct archive *, const struct darling_xar_reader *);
__attribute__((visibility("default")))
int darling_xar_write_format(struct archive *, const struct darling_xar_writer *);
#ifdef __cplusplus
}
#endif
#endif
