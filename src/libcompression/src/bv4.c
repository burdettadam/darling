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

#include <stdlib.h>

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

static size_t
decode_framed(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_size);

size_t
bv4_decode(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_size) {
    const uint8_t *start = src;
    size_t length = src_size;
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
                return decode_framed(dst, dst_size, start, length);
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

// Keep the incremental decoder from Darling's LZ4 stream support. The
// liblz4 block API requires a complete input block and cannot resume a
// sequence across partial input. Darwin also accepts short final literal
// runs that liblz4's fast block decoder does not accept.
#define MIN_MATCH 4
enum { HEADER, STORED, TOKEN, LITERAL_LENGTH, LITERALS, OFFSET_LOW, OFFSET_HIGH, MATCH_LENGTH, MATCH, FAILED };

// Moves count bytes of the current block from the input to the output and into the window.
static void
copy_through(struct bv4_decoder *d, const uint8_t **src, size_t *src_size, uint8_t **dst, size_t *dst_size, size_t count) {
    memcpy(*dst, *src, count);
    for (size_t done = 0; done < count;) {
        size_t at = (size_t) (d->written % sizeof d->window);
        size_t run = sizeof d->window - at < count - done ? sizeof d->window - at : count - done;
        memcpy(d->window + at, *src + done, run);
        d->written += run;
        done += run;
    }
    *src += count;
    *src_size -= count;
    *dst += count;
    *dst_size -= count;
}

static int
decode_stream(struct bv4_decoder *d, const uint8_t **src, size_t *src_size, uint8_t **dst, size_t *dst_size, int raw) {
    for (;;) {
        if (d->phase == HEADER) {
            size_t need = 4;
            if (d->header_size >= 4) {
                if (memcmp(d->header, "bv4$", 4) == 0)
                    return 1;
                if (memcmp(d->header, "bv4-", 4) == 0)
                    need = 8;
                else if (memcmp(d->header, "bv41", 4) == 0)
                    need = 12;
                else
                    return -1;
            }
            if (d->header_size < need) {
                if (*src_size == 0)
                    return 0;
                d->header[d->header_size++] = *(*src)++;
                (*src_size)--;
                continue;
            }
            d->header_size = 0;
            d->out_left = load32(d->header + 4);
            d->in_left = need == 12 ? load32(d->header + 8) : d->out_left;
            d->phase = need == 12 ? TOKEN : STORED;
        } else if (d->phase == STORED || d->phase == LITERALS) {
            size_t left = d->phase == STORED ? d->out_left : d->literals;
            size_t count = left < *src_size ? left : *src_size;
            if (count > *dst_size)
                count = *dst_size;
            if (count > 0) {
                copy_through(d, src, src_size, dst, dst_size, count);
                d->in_left -= (uint32_t) count;
                d->out_left -= (uint32_t) count;
            }
            if (d->phase == LITERALS)
                d->literals -= count;
            if (count < left)
                return 0;
            if (d->phase == STORED) {
                d->phase = HEADER;
            } else if (d->in_left > 0) {
                d->phase = OFFSET_LOW;
            } else {
                if (raw)
                    return 1;
                if (d->out_left != 0)
                    return -1;
                d->phase = HEADER;
            }
        } else if (d->phase == MATCH) {
            while (d->match > 0) {
                if (*dst_size == 0)
                    return 0;
                uint8_t byte = d->window[(d->written - d->offset) % sizeof d->window];
                d->window[d->written++ % sizeof d->window] = byte;
                *(*dst)++ = byte;
                (*dst_size)--;
                d->match--;
            }
            if (d->in_left == 0)
                return -1;
            d->phase = TOKEN;
        } else {
            // The remaining phases read one byte of the block.
            if (d->in_left == 0)
                return -1;
            if (*src_size == 0)
                return 0;
            uint8_t byte = *(*src)++;
            (*src_size)--;
            d->in_left--;
            switch (d->phase) {
            case TOKEN:
                d->literals = byte >> 4;
                d->match = (size_t) (byte & 15) + MIN_MATCH;
                d->phase = d->literals == 15 ? LITERAL_LENGTH : LITERALS;
                break;
            case LITERAL_LENGTH:
                d->literals += byte;
                if (byte != 255)
                    d->phase = LITERALS;
                break;
            case OFFSET_LOW:
                d->offset = byte;
                d->phase = OFFSET_HIGH;
                break;
            case OFFSET_HIGH:
                d->offset |= (size_t) byte << 8;
                if (d->offset == 0 || d->offset > d->written)
                    return -1;
                d->phase = d->match == 15 + MIN_MATCH ? MATCH_LENGTH : MATCH;
                break;
            default:
                d->match += byte;
                if (byte != 255)
                    d->phase = MATCH;
                break;
            }
            // Lengths past the block's size are malformed; checked as they grow, so they cannot overflow.
            if (((d->phase == LITERAL_LENGTH || d->phase == LITERALS)
                 && (d->literals > d->out_left || d->literals > d->in_left))
                || ((d->phase == MATCH_LENGTH || d->phase == MATCH) && d->match > d->out_left))
                return -1;
            if (d->phase == MATCH)
                d->out_left -= (uint32_t) d->match;
        }
    }
}

int
bv4_decode_stream(struct bv4_decoder *d, const uint8_t **src, size_t *src_size, uint8_t **dst, size_t *dst_size) {
    // decode_stream() stops in the middle of a sequence, so going on after an error would read what follows as its rest
    if (d->phase == FAILED)
        return -1;
    int status = decode_stream(d, src, src_size, dst, dst_size, 0);
    if (status < 0)
        d->phase = FAILED;
    return status;
}

static size_t
decode_framed(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_size) {
    struct bv4_decoder *d = calloc(1, sizeof(*d));
    if (!d)
        return 0;
    size_t room = dst_size;
    int status = bv4_decode_stream(d, &src, &src_size, &dst, &room);
    free(d);
    return status == 1 || (status == 0 && room == 0 && src_size > 0) ? dst_size - room : 0;
}

size_t
lz4_raw_encode(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_size) {
    if (src_size > LZ4_MAX_INPUT_SIZE || !dst_size)
        return 0;
    return LZ4_compress_default((const char *)src, (char *)dst, (int)src_size,
                                dst_size > INT_MAX ? INT_MAX : (int)dst_size);
}

size_t
lz4_raw_decode(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_size) {
    if (!src_size || src_size > UINT32_MAX || !dst_size)
        return 0;
    if (src_size <= INT_MAX) {
        int decoded = LZ4_decompress_safe((const char *)src, (char *)dst, (int)src_size,
                                           dst_size > INT_MAX ? INT_MAX : (int)dst_size);
        if (decoded >= 0)
            return (size_t)decoded;
    }
    struct bv4_decoder *d = calloc(1, sizeof(*d));
    if (!d)
        return 0;
    d->phase = TOKEN;
    d->in_left = (uint32_t)src_size;
    d->out_left = UINT32_MAX;
    size_t room = dst_size;
    int status = decode_stream(d, &src, &src_size, &dst, &room, 1);
    free(d);
    return status < 0 ? 0 : dst_size - room;
}
