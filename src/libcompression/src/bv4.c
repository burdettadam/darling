// Copyright (C) 2026 Lubos Dolezel
// COMPRESSION_LZ4 uses the bv4 framing observed through macOS's public
// compression_encode_buffer API (batch11b/data1.m; tests/src/compression_lz4_lzma.c).
// Keep that framing here and delegate the public LZ4 block format to upstream:
// https://github.com/lz4/lz4/blob/v1.10.0/doc/lz4_Block_format.md

#include "bv4.h"
#include <lz4.h>

#include <limits.h>
#include <stdint.h>
#include <string.h>

#define BV4_BLOCK_SIZE 65536

static void
store32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t) v;
    p[1] = (uint8_t) (v >> 8);
    p[2] = (uint8_t) (v >> 16);
    p[3] = (uint8_t) (v >> 24);
}

static uint32_t
load32(const uint8_t *p) {
    return (uint32_t) p[0] | ((uint32_t) p[1] << 8) | ((uint32_t) p[2] << 16) | ((uint32_t) p[3] << 24);
}

size_t
bv4_encode(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_size) {
    size_t written = 0;
    while (src_size > 0) {
        size_t block = src_size < BV4_BLOCK_SIZE ? src_size : BV4_BLOCK_SIZE;
        size_t room = dst_size - written;
        if (room < 12)
            return 0;
        uint8_t *out = dst + written;
        size_t capacity = room - 12;
        if (capacity >= block)
            capacity = block - 1;
        int coded = capacity ? LZ4_compress_default((const char *) src, (char *) out + 12,
                                                    (int) block, (int) capacity) : 0;
        if (coded > 0) {
            memcpy(out, "bv41", 4);
            store32(out + 4, (uint32_t) block);
            store32(out + 8, (uint32_t) coded);
            written += 12 + (size_t) coded;
        } else {
            if (room - 8 < block)
                return 0;
            memcpy(out, "bv4-", 4);
            store32(out + 4, (uint32_t) block);
            memcpy(out + 8, src, block);
            written += 8 + block;
        }
        src += block;
        src_size -= block;
    }
    if (dst_size - written < 4)
        return 0;
    memcpy(dst + written, "bv4$", 4);
    return written + 4;
}

size_t
bv4_decode(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_size) {
    size_t written = 0;
    while (src_size >= 4) {
        if (memcmp(src, "bv4$", 4) == 0)
            return written;
        if (src_size < 8)
            return 0;
        uint32_t usize = load32(src + 4);
        size_t room = dst_size - written;
        if (memcmp(src, "bv4-", 4) == 0) {
            if (src_size - 8 < usize)
                return 0;
            size_t copy = usize < room ? usize : room;
            if (copy)
                memcpy(dst + written, src + 8, copy);
            written += copy;
            if (copy < usize)
                return written;
            src += 8 + (size_t) usize;
            src_size -= 8 + (size_t) usize;
        } else if (memcmp(src, "bv41", 4) == 0) {
            if (src_size < 12)
                return 0;
            uint32_t csize = load32(src + 8);
            if (src_size - 12 < csize || csize > INT_MAX || usize > INT_MAX)
                return 0;

            // Matches can reference previously decoded blocks, including stored
            // blocks (macOS multi-block fixture in compression_lz4_lzma.c).
            // The LZ4 format uses 16-bit offsets; retain only the last 64 KiB.
            size_t history = written < BV4_BLOCK_SIZE ? written : BV4_BLOCK_SIZE;
            char *out = (char *) dst + written;
            const char *dict = out - history;
            size_t count = usize < room ? usize : room;
            if (count == 0 && usize != 0)
                return written;

            // Full blocks must decode to their declared size. For a short
            // destination, use the bounded partial API to preserve prefix output.
            int decoded;
            if (count < usize)
                decoded = LZ4_decompress_safe_partial_usingDict((const char *) src + 12,
                    out, (int) csize, (int) count, (int) count, dict, (int) history);
            else
                decoded = LZ4_decompress_safe_usingDict((const char *) src + 12,
                    out, (int) csize, (int) count, dict, (int) history);
            if (decoded < 0 || (size_t) decoded != count)
                return 0;
            written += count;
            if (count < usize)
                return written;
            src += 12 + (size_t) csize;
            src_size -= 12 + (size_t) csize;
        } else {
            return 0;
        }
    }
    return 0;
}
