// Exercise the real raw-image constructors, not just the libblkid prototype.
#include "AppleDisk.h"
#include "GPTDisk.h"
#include "FileReader.h"
#ifdef DARLING_DMG_GUEST_BLKID
#include "GuestPartitionMap.h"
#include "exceptions.h"
#endif
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <iostream>
#include <iomanip>
#include <sstream>

static void hex(std::ostream& output, const std::string& value) {
    for (unsigned char c : value)
        output << std::hex << std::setw(2) << std::setfill('0') << unsigned(c);
    output << std::dec;
}

// Keep successful and malformed-image receipts unchanged. An unexpected
// transport failure must identify its failing operation instead of returning
// only a status shared by several independent descriptor checks.
static int transportFailure(std::ostream& diagnostic, int status, const char* operation, int error) {
    diagnostic << operation << " (errno=" << error << ")\n";
    return status;
}

static int probe(const char* path, bool readOnly, std::ostream& output, std::ostream& diagnostic) {
#ifndef DARLING_DMG_GUEST_BLKID
    (void)readOnly;
#endif
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return transportFailure(diagnostic, 2, "open image read-only", errno);
    struct Close { int fd; ~Close() { close(fd); } } closeFd{fd};
    if (lseek(fd, 7, SEEK_SET) != 7) return transportFailure(diagnostic, 2, "seek image", errno);
    try {
        auto reader = std::make_shared<FileReader>(fd);
#ifdef DARLING_DMG_GUEST_BLKID
        // A native parser must never upgrade a write-only guest descriptor into
        // a readable host fd. Test the transport itself before parsing.
        errno = 0;
        const int writeOnlyFd = open(path, O_WRONLY | O_CLOEXEC);
        const int writeOpenError = errno;
        if (readOnly) {
            // A selected read-only object must not require a successful
            // writable open merely to qualify its partition reader.
            if (writeOnlyFd >= 0) {
                close(writeOnlyFd);
                return transportFailure(diagnostic, 6, "write-only open unexpectedly succeeded", 0);
            }
            if (writeOpenError != EACCES && writeOpenError != EROFS && writeOpenError != EPERM)
                return transportFailure(diagnostic, 6, "write-only open returned unexpected error", writeOpenError);
            char value = 0;
            errno = 0;
            const ssize_t written = write(fd, &value, 1);
            const int writeError = errno;
            if (written != -1 || writeError != EBADF)
                return transportFailure(diagnostic, 6, "write on read-only descriptor returned unexpected result", writeError);
        } else {
            if (writeOnlyFd < 0) return transportFailure(diagnostic, 6, "open write-only control", writeOpenError);
            Close closeWrite{writeOnlyFd};
            auto writeOnly = std::make_shared<FileReader>(writeOnlyFd);
            std::vector<PartitionedDisk::Partition> deniedRows;
            bool denied = false;
            try { guestPartitionMap(writeOnly, DMG_SNAPSHOT_GPT, deniedRows); }
            catch (const io_error&) { denied = true; }
            if (!denied || !deniedRows.empty()) return transportFailure(diagnostic, 6, "write-only snapshot was not rejected", 0);
        }
        // Reject an invalid input before writing any output rows.
        dmg_snapshot_partition sentinel{};
        sentinel.number = 123;
        uint32_t count = 99;
        char data = 0;
        if (darling_dmg_probe_snapshot(&data, DMG_SNAPSHOT_MAX_BYTES + 1ull,
                DMG_SNAPSHOT_GPT, &sentinel, 1, &count) != 1 ||
            count != 0 || sentinel.number != 123) return 7;
#endif

        std::unique_ptr<PartitionedDisk> disk;
        const bool gpt = GPTDisk::isGPTDisk(reader);
        if (!gpt && !AppleDisk::isAppleDisk(reader)) return 3;
#ifdef DARLING_DMG_GUEST_BLKID
        // Exercise the actual adapter directly, not just a constructor which
        // may fall back on a legacy reader for unsupported inputs.
        std::vector<PartitionedDisk::Partition> adapterRows;
        if (!guestPartitionMap(reader, gpt ? DMG_SNAPSHOT_GPT : DMG_SNAPSHOT_APM, adapterRows))
            return 8;
#endif
        if (gpt) disk.reset(new GPTDisk(reader));
        else disk.reset(new AppleDisk(reader));
        if (lseek(fd, 0, SEEK_CUR) != 7) return 4;
        const auto& partitions = disk->partitions();
#ifdef DARLING_DMG_GUEST_BLKID
        if (adapterRows.size() != partitions.size()) return 8;
        for (size_t i = 0; i < partitions.size(); ++i) {
            const auto& a = adapterRows[i];
            const auto& b = partitions[i];
            if (a.offset != b.offset || a.size != b.size || a.type != b.type || a.name != b.name)
                return 8;
        }
#endif
        for (size_t i = 0; i < partitions.size(); ++i) {
            const auto& part = partitions[i];
            auto sub = disk->readerForPartition(i);
            char a = 0, b = 0;
            if (sub->length() != part.size ||
                sub->read(&a, 1, 0) != 1 ||
                pread(fd, &b, 1, part.offset) != 1 || a != b ||
                sub->read(&a, 1, part.size) != 0) return 5;
            output << part.offset << '\t' << part.size << '\t';
            hex(output, part.type); output << '\t'; hex(output, part.name); output << '\n';
        }
        if (lseek(fd, 0, SEEK_CUR) != 7) return 4;
    } catch (const std::exception& error) {
        diagnostic << error.what() << '\n';
        return 1;
    }
    return 0;
}

#ifdef DARLING_DMG_GUEST_BLKID
// Test-only caller integration. Each parse uses the same implementation as
// the ordinary Mach-O executable, with a read-only descriptor and no fallback.
// The selected caller always uses its managed /data paths. Only the standalone
// qualification CLI can point at a separately authored fixture directory.
static int selectedCorpus(const std::string& directory) {
    const char* names[] = {"selected-disk-gpt.img", "selected-disk-apm.img",
                           "selected-disk-invalid.img"};
    const int expected[] = {0, 0, 1};
    int outcome = 0;
    for (size_t i = 0; i < 3; ++i) {
        std::ostringstream output, diagnostic;
        const std::string path = directory + "/" + names[i];
        const int status = probe(path.c_str(), true, output, diagnostic);
        const std::string rows = output.str(), error = diagnostic.str();
        if (rows.size() > 4096 || error.size() > 1024) return 9;
        std::cout << "MACH_DISK_PARSER_CASE\tdata/" << names[i] << '\t' << status << '\t';
        hex(std::cout, rows); std::cout << '\t'; hex(std::cout, error); std::cout << '\n';
        if (status != expected[i]) {
            // This transcript is captured separately from parser stdout.
            // Report only if the expected status fails; valid images and
            // malformed-image rejection retain their exact receipt bytes.
            std::cerr << "FAIL selected disk " << names[i] << ": expected status "
                      << expected[i] << ", got " << status;
            if (!error.empty()) std::cerr << ": " << error;
            else std::cerr << '\n';
            outcome = 9;
        }
    }
    std::cout.flush();
    return std::cout && outcome == 0 ? 0 : 9;
}

// A C linkage entry point lets the source-bound initial Mach-O caller
// exercise the actual C++ parser in the same managed instance, without a
// second launch, native descriptor export, or a separate fallback reader.
extern "C" int darling_selected_disk_parser(void) {
    return selectedCorpus("/data");
}
#endif

#ifndef DARLING_DMG_SELECTED_LINK
int main(int argc, char** argv) {
#ifdef DARLING_DMG_GUEST_BLKID
    if (argc == 3 && std::strcmp(argv[1], "--selected-corpus-root") == 0)
        return selectedCorpus(argv[2]);
#endif
    const bool readOnly = argc == 3 && std::strcmp(argv[2], "--read-only") == 0;
    if (argc != 2 && !readOnly) return 2;
    return probe(argv[1], readOnly, std::cout, std::cerr);
}
#endif
