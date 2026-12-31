/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef MLDR_RUST_IMAGE_H
#define MLDR_RUST_IMAGE_H

#include <burdettie_macho.h>
#include <sys/stat.h>
#include "fat_slice.h"

_Static_assert(sizeof(struct bm_image_v1) == 32, "image ABI");
_Static_assert(sizeof(struct bm_request_v1) == 64, "request ABI");
_Static_assert(sizeof(struct bm_layout_v1) == 64, "layout ABI");
_Static_assert(sizeof(struct bm_run_v1) == 24, "permissions ABI");

struct mldr_image_view {
	struct bm_image_v1 image;
	uint64_t slice_size;
	uint32_t* offsets;
	uint8_t* bytes;
};

static void mldr_read_exact(int fd, void* buf, size_t length, off_t offset)
{
	uint8_t* next = buf;
	while (length != 0) {
		ssize_t got = pread(fd, next, length, offset);
		if (got < 0 && errno == EINTR)
			continue;
		if (got <= 0) {
			fputs("Cannot read Mach-O metadata\n", stderr);
			exit(1);
		}
		next += got;
		offset += got;
		length -= got;
	}
}

// The signing gate may supply a different descriptor. Check the selected
// row again on the actual backing file, including the 64-bit slice length.
static bool mldr_same_slice(int fd, uint64_t file_size, const struct mldr_fat_slice* selected)
{
	uint8_t prefix[MLDR_FAT_MAX_HEADER];
	size_t len = file_size < sizeof(prefix) ? file_size : sizeof(prefix);
	mldr_read_exact(fd, prefix, len, 0);
	struct bm_table_v1 table;
	if (bm_candidates_v1(prefix, len, file_size, &table, sizeof(table)) != BM_OK)
		return false;
	for (size_t i = 0; i < table.count; i++) {
		const struct bm_arch_v1* row = &table.rows[i];
		if (row->offset == selected->offset && row->size == selected->size &&
		    row->cpu == selected->cputype && row->subtype == selected->cpusubtype)
			return true;
	}
	return false;
}

// Use owned storage so a Rust reference never aliases a mutable file mapping.
// The C backend may convert a validated PPC command block in place afterwards.
static struct mldr_image_view mldr_read_image(int fd, off_t offset,
		const struct mldr_fat_slice* selected, const void* raw_header, size_t header_size,
		uint32_t ncmds, uint32_t sizeofcmds, uint32_t cpu, bool swapped, size_t alignment)
{
	struct stat st;
	if (fstat(fd, &st) || offset < 0 || st.st_size < offset ||
	    (selected && (selected->offset != (uint64_t)offset || selected->cputype != cpu ||
	                  !mldr_same_slice(fd, st.st_size, selected)))) {
		fputs("Invalid Mach-O slice on backing descriptor\n", stderr);
		exit(1);
	}
	struct mldr_image_view view = {0};
	view.slice_size = selected ? selected->size : (uint64_t)(st.st_size - offset);
	const size_t length = header_size + (size_t)sizeofcmds;
	if (length < header_size || length > view.slice_size) {
		fputs("Load commands run past the end of the file or slice\n", stderr);
		exit(1);
	}
	if (ncmds > sizeofcmds / 8 || (!ncmds && sizeofcmds)) {
		fputs("Mach-O command count is malformed\n", stderr);
		exit(1);
	}
	// Both regions have the same lifetime. Rust initializes every offset
	// on success. Keep the tail aligned even for a malformed command size.
	const size_t mask = _Alignof(uint32_t) - 1;
	const size_t tail = (length + mask) & ~mask;
	if (tail < length || ncmds > (SIZE_MAX - tail) / sizeof(*view.offsets)) {
		fputs("Mach-O metadata is too large\n", stderr);
		exit(1);
	}
	view.bytes = malloc(tail + ncmds * sizeof(*view.offsets));
	if (!view.bytes) {
		fputs("Cannot allocate Mach-O metadata\n", stderr);
		exit(1);
	}
	view.offsets = ncmds ? (uint32_t*)(view.bytes + tail) : NULL;
	mldr_read_exact(fd, view.bytes, length, offset);
	if (memcmp(view.bytes, raw_header, header_size)) {
		fputs("Mach-O header changed during admission\n", stderr);
		exit(1);
	}
	const int status = bm_inspect_v1(view.bytes, length, view.slice_size, alignment,
			view.offsets, ncmds, &view.image, sizeof(view.image));
	if (status != BM_OK) {
		const char* msg;
		switch (status) {
			case BM_MALFORMED: msg = "Mach-O command is malformed"; break;
			case BM_SHORT: msg = "Mach-O command is truncated or has an invalid layout"; break;
			case BM_BAD_PATH: msg = "Dynamic linker name is not inside its command"; break;
			case BM_SHORT_THREAD:
			case BM_BAD_THREAD: {
				const char* arch = cpu == CPU_TYPE_X86 ? "i386" :
					cpu == CPU_TYPE_X86_64 ? "x86_64" : cpu == CPU_TYPE_ARM64 ? "ARM64" : "PowerPC";
				if (status == BM_SHORT_THREAD)
					fprintf(stderr, "Truncated %s LC_UNIXTHREAD command\n", arch);
				else
					fprintf(stderr, "Invalid %s LC_UNIXTHREAD state\n", arch);
				exit(1);
			}
			case BM_ADDRESS_32: msg = "Mach-O segment reaches past 4 GiB"; break;
			case BM_FILE_RANGE: msg = "Mach-O segment reaches past the end of the file or slice"; break;
			case BM_CAPACITY: msg = "Too many segments in Mach-O binary"; break;
			default: msg = "Invalid Mach-O header or commands"; break;
		}
		fprintf(stderr, "%s\n", msg);
		exit(1);
	}
	if (view.image.cpu != cpu || view.image.big_endian != swapped ||
	    view.image.width != (header_size == sizeof(struct mach_header_64) ? 64 : 32)) {
		fputs("Invalid Mach-O header or commands\n", stderr);
		exit(1);
	}
	return view;
}

#endif
