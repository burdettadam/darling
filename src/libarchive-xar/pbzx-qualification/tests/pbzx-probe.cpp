// Standalone qualification for an experimental libarchive PBZX filter.
// Not part of the current CPIO/GZIP gate until the fork implements PBZX.
#include <archive.h>
#include <archive_entry.h>
#include <cstring>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    const std::string mode(argv[2]);
    const bool reject = mode == "reject";
    const bool tar = mode == "tar";
    const bool unclaimed = mode == "unclaimed";
    if (!reject && !tar && !unclaimed && mode != "accept") return 2;
    std::unique_ptr<archive, decltype(&archive_read_free)> a(archive_read_new(), archive_read_free);
    if (!a || archive_read_support_filter_all(a.get()) < ARCHIVE_WARN ||
        (tar ? archive_read_support_format_tar(a.get()) : archive_read_support_format_raw(a.get())) != ARCHIVE_OK)
        return 2;
    int rc = archive_read_open_filename(a.get(), argv[1], 31);
    archive_entry* entry = nullptr;
    if (rc == ARCHIVE_OK) rc = archive_read_next_header(a.get(), &entry);
    if (rc < ARCHIVE_OK) return reject ? 0 : 1;
    if (rc != ARCHIVE_OK) return reject ? 0 : 1;
    bool pbzx = false;
    for (int i=0; i<archive_filter_count(a.get()); ++i) {
        const char* name=archive_filter_name(a.get(), i);
        if (name && !std::strcmp(name,"pbzx")) pbzx = true;
    }
    if (!reject && ((tar || unclaimed) ? pbzx : !pbzx)) return 1;
    if (tar && std::strcmp(archive_entry_pathname(entry),"pbzx.c")) return 1;
    std::ifstream expected;
    if (!reject && !tar) {
        expected.open(argv[3],std::ios::binary);
        if (!expected) return 2;
    }
    char data[4096], compare[4096];
    la_ssize_t n;
    size_t tarBytes = 0;
    while ((n=archive_read_data(a.get(),data,sizeof(data)))>0) {
        if (tar) {
            if (n > 3 - static_cast<la_ssize_t>(tarBytes) ||
                std::memcmp(data, "abc" + tarBytes, n)) return 1;
            tarBytes += n;
        } else if (!reject) {
            expected.read(compare,n);
            if (expected.gcount()!=n || std::memcmp(data,compare,n)) return 1;
        }
    }
    if (reject) return n < 0 ? 0 : 1;
    if (n != 0 || (tar && tarBytes != 3) || (!tar && expected.peek()!=std::char_traits<char>::eof())) return 1;
    return archive_read_next_header(a.get(),&entry)==ARCHIVE_EOF ? 0 : 1;
}
