/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef DARLING_ICNS_CONTAINER_H
#define DARLING_ICNS_CONTAINER_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>

/* Shared container validation for host build tools and guest frameworks.
 * Icon decoding, masks, and Darwin handle ownership remain separate. */
static inline uint32_t darling_icns_read32(const uint8_t *p) {
	return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}
static inline void darling_icns_write32(uint8_t *p, uint32_t v) {
	p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v;
}
static inline size_t darling_icns_family_size(const void *data, size_t available) {
	if (!data || available < 8 || memcmp(data, "icns", 4))
		return 0;
	uint32_t size = darling_icns_read32((const uint8_t *)data + 4);
	return size >= 8 && size <= available ? size : 0;
}
struct darling_icns_element {
	uint32_t type;
	const uint8_t *data;
	uint32_t size;
};
/* Returns 1 for an element, 0 at end, -1 for a malformed element.
 * The caller first establishes the family length and initializes offset to 8. */
static inline int darling_icns_next(const uint8_t *data, size_t length,
		size_t *offset, struct darling_icns_element *element) {
	if (*offset == length) return 0;
	if (*offset > length || length - *offset < 8) return -1;
	const uint8_t *p = data + *offset;
	uint32_t size = darling_icns_read32(p + 4);
	if (size < 8 || size > length - *offset) return -1;
	element->type = darling_icns_read32(p);
	element->data = p + 8;
	element->size = size - 8;
	*offset += size;
	return 1;
}
/* Validate the entire declared element chain before allocating any handles.
 * Bytes following the declared family length remain outside the family. */
static inline size_t darling_icns_validate(const void *data, size_t available) {
	size_t total = darling_icns_family_size(data, available), offset = 8;
	struct darling_icns_element element;
	int result;
	if (!total) return 0;
	while ((result = darling_icns_next((const uint8_t *)data,total,&offset,&element)) == 1) {}
	return result == 0 ? total : 0;
}
/* The writer owns its allocation. All appends are checked against the
 * format's uint32_t length limit, and a failed element append is atomic. */
struct darling_icns_buffer { uint8_t *data; size_t len, cap; };
static inline int darling_icns_reserve(struct darling_icns_buffer *b, size_t n) {
	if (b->len > UINT32_MAX || n > UINT32_MAX - b->len) return 0;
	size_t need = b->len + n;
	if (need <= b->cap) return 1;
	size_t cap = b->cap ? b->cap : 256;
	while (cap < need) {
		if (cap > UINT32_MAX / 2) { cap = need; break; }
		cap *= 2;
	}
	uint8_t *data = (uint8_t *)realloc(b->data, cap);
	if (!data) return 0;
	b->data = data; b->cap = cap;
	return 1;
}
static inline int darling_icns_append(struct darling_icns_buffer *b, const void *p, size_t n) {
	if ((n && !p) || !darling_icns_reserve(b, n)) return 0;
	if (n) memcpy(b->data + b->len, p, n);
	b->len += n;
	return 1;
}
static inline int darling_icns_begin(struct darling_icns_buffer *b) {
	const uint8_t hdr[8] = {'i','c','n','s',0,0,0,8};
	return b->len == 0 && darling_icns_append(b, hdr, sizeof(hdr));
}
static inline int darling_icns_add(struct darling_icns_buffer *b, uint32_t type,
		const void *payload, size_t n) {
	if ((n && !payload) || b->len < 8 || n > UINT32_MAX - 8 ||
	    !darling_icns_reserve(b, n + 8)) return 0;
	uint8_t *p = b->data + b->len;
	darling_icns_write32(p, type);
	darling_icns_write32(p + 4, (uint32_t)(n + 8));
	if (n) memcpy(p + 8, payload, n);
	b->len += n + 8;
	return 1;
}
static inline int darling_icns_finish(struct darling_icns_buffer *b) {
	if (b->len < 8 || b->len > UINT32_MAX || memcmp(b->data, "icns", 4)) return 0;
	darling_icns_write32(b->data + 4, (uint32_t)b->len);
	return 1;
}
/* Existing Darling legacy RGB/ARGB plane coding, shared by encode/decode.
 * Every run must fit both the encoded input and the requested plane. The
 * caller discards the destination image on error. */
static inline const uint8_t *darling_icns_unpack_plane(const uint8_t *s,
		const uint8_t *end, uint8_t *plane, size_t n, size_t stride) {
	if (!s || !end || s > end || !stride ||
	    (n && (!plane || n-1 > SIZE_MAX/stride))) return NULL;
	size_t at = 0;
	while (at < n) {
		if (s == end) return NULL;
		uint8_t control = *s++;
		size_t count = control < 128 ? control + 1u : control - 125u;
		if (count > n-at) return NULL;
		if (control < 128) {
			if (count > (size_t)(end-s)) return NULL;
			for (size_t i=0; i<count; ++i) plane[(at+i)*stride] = *s++;
		} else {
			if (s == end) return NULL;
			uint8_t value = *s++;
			for (size_t i=0; i<count; ++i) plane[(at+i)*stride] = value;
		}
		at += count;
	}
	return s;
}

static inline int darling_icns_pack_plane(struct darling_icns_buffer *out,
		const uint8_t *src, size_t n, size_t stride) {
	if (!stride || (n && (!src || n-1 > SIZE_MAX/stride))) return 0;
	size_t start = out->len;
	for (size_t i=0; i<n;) {
		size_t run=1;
		while (run < n-i && run < 130 && src[(i+run)*stride] == src[i*stride]) ++run;
		if (run >= 3) {
			uint8_t packet[2] = {(uint8_t)(run+125),src[i*stride]};
			if (!darling_icns_append(out,packet,sizeof(packet))) goto fail;
			i += run;
		} else {
			uint8_t packet[129];
			size_t lit=0;
			while (lit < n-i && lit < 128) {
				size_t r=1;
				while (r < n-i-lit && r < 3 &&
				       src[(i+lit+r)*stride] == src[(i+lit)*stride]) ++r;
				if (r >= 3) break;
				packet[lit+1]=src[(i+lit)*stride];
				++lit;
			}
			if (!lit) goto fail; // a run of three was handled above
			packet[0]=(uint8_t)(lit-1);
			if (!darling_icns_append(out,packet,lit+1)) goto fail;
			i += lit;
		}
	}
	return 1;
fail:
	out->len=start;
	return 0;
}
#endif
