/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef DARLING_ICNS_CONTAINER_H
#define DARLING_ICNS_CONTAINER_H
#include <stddef.h>
#include <stdint.h>
#include <string.h>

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
#endif
