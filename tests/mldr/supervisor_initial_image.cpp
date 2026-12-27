// SPDX-License-Identifier: GPL-3.0-or-later
#include "../../src/startup/supervisor-initial-image.hpp"
#include <cassert>
#include <cstring>
#include <sys/mman.h>

using namespace DarlingServer;
int main() {
    FD source(memfd_create("selected-image-test", MFD_CLOEXEC));
    assert(source.fd() >= 0);
    char bytes[64];
    std::memset(bytes, 'a', sizeof(bytes));
    assert(write(source.fd(), bytes, sizeof(bytes)) == sizeof(bytes));
    assert(lseek(source.fd(), 7, SEEK_SET) == 7);
    SupervisorInitialImage::Digest digest{};
    unsigned length = 0;
    assert(EVP_Digest(bytes, sizeof(bytes), digest.data(), &length, EVP_sha256(), nullptr) == 1);
    assert(length == digest.size());
    std::optional<SupervisorInitialImage> image;
    assert(SupervisorInitialImage::prepare(source.fd(), digest, image) == 0);
    const int owned = image->descriptor();
    assert(owned > 2 && image->size() == sizeof(bytes) && image->digest() == digest);
    assert(lseek(source.fd(), 0, SEEK_CUR) == 7);
    assert(lseek(owned, 0, SEEK_CUR) == 0);
    assert(fcntl(owned, F_GETFD) & FD_CLOEXEC);
    assert((fcntl(owned, F_GETFL) & O_ACCMODE) == O_RDONLY);
    assert(mldr_initial_image_validate(owned) == 0);
    std::optional<SupervisorInitialImage> pinned;
    assert(lseek(owned, 3, SEEK_SET) == 3);
    assert(SupervisorInitialImage::pin(owned, digest, pinned) == 0);
    struct stat original{}, retained{};
    assert(fstat(owned, &original) == 0 && fstat(pinned->descriptor(), &retained) == 0);
    assert(original.st_dev == retained.st_dev && original.st_ino == retained.st_ino);
    assert(pinned->descriptor() != owned && (fcntl(pinned->descriptor(), F_GETFD) & FD_CLOEXEC));
    assert(lseek(owned, 0, SEEK_CUR) == 3 && lseek(pinned->descriptor(), 0, SEEK_CUR) == 3);
    const int retainedDescriptor = pinned->descriptor();
    auto wrong = digest; wrong[0] ^= 1;
    assert(SupervisorInitialImage::pin(owned, wrong, pinned) == -ESTALE);
    assert(SupervisorInitialImage::pin(source.fd(), digest, pinned) != 0);
    char unsealedPath[64];
    assert(snprintf(unsealedPath, sizeof(unsealedPath), "/proc/self/fd/%d", source.fd()) > 0);
    FD unsealedReadonly(open(unsealedPath, O_RDONLY | O_CLOEXEC));
    assert(unsealedReadonly.fd() >= 0);
    assert(SupervisorInitialImage::pin(unsealedReadonly.fd(), digest, pinned) != 0);
    assert(SupervisorInitialImage::pin(-1, digest, pinned) == -EBADF);
    assert(pinned->descriptor() == retainedDescriptor);
    pinned.reset();
    assert(fcntl(owned, F_GETFD) >= 0);
    errno = 0;
    assert(write(owned, bytes, 1) == -1 && errno == EBADF);
    bytes[0] = 'b';
    assert(pwrite(source.fd(), bytes, sizeof(bytes), 0) == sizeof(bytes));
    char copy[sizeof(bytes)];
    assert(pread(owned, copy, sizeof(copy), 0) == sizeof(copy) && copy[0] == 'a');
    // Refusals preserve the previously owned image.
    assert(SupervisorInitialImage::prepare(source.fd(), digest, image) == -ESTALE);
    assert(image->descriptor() == owned);
    assert(SupervisorInitialImage::prepare(-1, digest, image) == -EBADF);
    FD directory(open("/tmp", O_RDONLY | O_DIRECTORY | O_CLOEXEC));
    assert(SupervisorInitialImage::prepare(directory.fd(), digest, image) == -EINVAL);
    assert(ftruncate(source.fd(), 32) == 0);
    assert(SupervisorInitialImage::prepare(source.fd(), digest, image) == -EINVAL);
    assert(ftruncate(source.fd(), MLDR_INITIAL_IMAGE_MAX + 1) == 0);
    assert(SupervisorInitialImage::prepare(source.fd(), digest, image) == -EFBIG);
    assert(image->descriptor() == owned);
    image.reset();
    errno = 0;
    assert(fcntl(owned, F_GETFD) == -1 && errno == EBADF);
}
