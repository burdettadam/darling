// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <darlingserver/native-private-fd.hpp>
#include <array>
#include <algorithm>
#include <cstdint>
#include <memory>
#include <optional>
#include <openssl/evp.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cstdio>
#include <cstdlib>
#include "mldr/initial_image.h"
extern "C" {
#include "mldr/image_protection.h"
}

namespace DarlingServer {
// Owns bytes only. The service must independently select the source and
// expected digest. Preparing a snapshot confers no launch or memory authority.
class SupervisorInitialImage final {
public:
    using Digest = std::array<uint8_t, 32>;
private:
    FD _image;
    size_t _size;
    Digest _digest;
    SupervisorInitialImage(FD image, size_t size, Digest digest):
        _image(std::move(image)), _size(size), _digest(digest) {}
public:
    SupervisorInitialImage(SupervisorInitialImage&&) = default;
    SupervisorInitialImage& operator=(SupervisorInitialImage&&) = default;
    int descriptor() const noexcept { return _image.fd(); }
    size_t size() const noexcept { return _size; }
    const Digest& digest() const noexcept { return _digest; }

    // Single-threaded child only, after clearing the environment. Transfer a
    // private alias, never the supervisor's retained descriptor.
    static int exportForLoader(int alias) {
        if (int error = mldr_initial_image_validate(alias)) return error;
        const int flags = fcntl(alias, F_GETFD);
        if (flags < 0) return -errno;
        if (!(flags & FD_CLOEXEC)) return -EINVAL;
        char value[sizeof("1:2147483647")];
        const int length = snprintf(value, sizeof(value), "1:%d", alias);
        if (length <= 0 || static_cast<size_t>(length) >= sizeof(value)) return -EINVAL;
        if (getenv(MLDR_INITIAL_IMAGE_ENV_NAME)) return -EEXIST;
        if (setenv(MLDR_INITIAL_IMAGE_ENV_NAME, value, 0)) return -errno;
        if (fcntl(alias, F_SETFD, flags & ~FD_CLOEXEC)) {
            const int error = -errno;
            unsetenv(MLDR_INITIAL_IMAGE_ENV_NAME);
            return error;
        }
        return 0;
    }

    // Retain the same sealed object, without copying or changing its offset.
    // The launch owner supplies the independently selected content digest.
    static int pin(int sealedSource, const Digest& expected,
            std::optional<SupervisorInitialImage>& output) {
        FD readonly(fcntl(sealedSource, F_DUPFD_CLOEXEC, 3));
        if (readonly.fd() < 0) return -errno;
        if (int error = mldr_initial_image_validate(readonly.fd())) return error;
        struct stat snapshot{};
        if (fstat(readonly.fd(), &snapshot)) return -errno;
        if (snapshot.st_size <= 32) return -EINVAL;
        if (static_cast<uint64_t>(snapshot.st_size) > MLDR_INITIAL_IMAGE_MAX) return -EFBIG;
        std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)>
            hash(EVP_MD_CTX_new(), EVP_MD_CTX_free);
        if (!hash) return -ENOMEM;
        if (EVP_DigestInit_ex(hash.get(), EVP_sha256(), nullptr) != 1) return -EIO;
        uint8_t bytes[16384];
        off_t offset = 0;
        while (offset < snapshot.st_size) {
            const size_t remaining = static_cast<size_t>(snapshot.st_size - offset);
            const auto count = pread(readonly.fd(), bytes, std::min(remaining, sizeof(bytes)), offset);
            if (count < 0 && errno == EINTR) continue;
            if (count <= 0) return count < 0 ? -errno : -EIO;
            if (EVP_DigestUpdate(hash.get(), bytes, static_cast<size_t>(count)) != 1) return -EIO;
            offset += count;
        }
        Digest observed{};
        unsigned int digestSize = 0;
        if (EVP_DigestFinal_ex(hash.get(), observed.data(), &digestSize) != 1 ||
                digestSize != observed.size()) return -EIO;
        if (observed != expected) return -ESTALE;
        output = SupervisorInitialImage(std::move(readonly), static_cast<size_t>(snapshot.st_size), observed);
        return 0;
    }

    // Borrow the selected source. Preserve its offset and leave output intact
    // on refusal. No pathname lookup or executable inheritance is performed.
    static int prepare(int source, const Digest& expected,
            std::optional<SupervisorInitialImage>& output) {
        struct stat before{}, after{};
        if (fstat(source, &before)) return -errno;
        if (!S_ISREG(before.st_mode) || before.st_size <= 32) return -EINVAL;
        if (static_cast<uint64_t>(before.st_size) > MLDR_INITIAL_IMAGE_MAX) return -EFBIG;
        const int copied = mldr_snapshot_image_bounded(source, MLDR_INITIAL_IMAGE_MAX);
        if (copied < 0) return copied;
        FD writable(copied);
        if (int error = moveAboveStdio(writable)) return error;
        uint8_t extra;
        ssize_t tail;
        do { tail = pread(source, &extra, 1, before.st_size); } while (tail < 0 && errno == EINTR);
        if (tail < 0) return -errno;
        if (tail) return -ESTALE;
        if (fstat(source, &after)) return -errno;
        if (before.st_dev != after.st_dev || before.st_ino != after.st_ino ||
                before.st_size != after.st_size ||
                before.st_mtim.tv_sec != after.st_mtim.tv_sec ||
                before.st_mtim.tv_nsec != after.st_mtim.tv_nsec ||
                before.st_ctim.tv_sec != after.st_ctim.tv_sec ||
                before.st_ctim.tv_nsec != after.st_ctim.tv_nsec) return -ESTALE;
        char path[64];
        const int length = std::snprintf(path, sizeof(path), "/proc/self/fd/%d", writable.fd());
        if (length < 0 || static_cast<size_t>(length) >= sizeof(path)) return -EOVERFLOW;
        FD readonly(open(path, O_RDONLY | O_CLOEXEC));
        if (readonly.fd() < 0) return -errno;
        if (int error = moveAboveStdio(readonly)) return error;
        writable = FD();
        struct stat snapshot{};
        if (fstat(readonly.fd(), &snapshot)) return -errno;
        if (snapshot.st_size != before.st_size) return -ESTALE;
        return pin(readonly.fd(), expected, output);
    }
};
}
