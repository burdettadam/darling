// SPDX-License-Identifier: GPL-3.0-only
#include "texturecodec/texturecodec.h"
#include "astcenc.h"
#include <string.h>

namespace {
// LDR decoding maps HDR endpoints to magenta. Check only partitions with
// texels, since a legal partition seed can leave a partition empty.
bool invalid(const astcenc_block_info& info, const uint8_t* block)
{
	if (info.is_error_block)
		return true;
	if (info.is_constant_block)
		return (block[1] & 2) != 0; // FP16 void extent
	unsigned hdr = 0;
	for (unsigned p = 0; p < info.partition_count; ++p) {
		switch (info.color_endpoint_modes[p]) {
		case 2: case 3: case 7: case 11: case 14: case 15:
			hdr |= 1u << p;
		}
	}
	for (unsigned i = 0; hdr && i < info.texel_count; ++i)
		if (hdr & (1u << info.partition_assignment[i]))
			return true;
	return false;
}

// ImageIO accepts even malformed LDR void extents and rounds UNORM16.
void constant(const uint8_t* block, uint8_t* out, size_t stride,
              uint32_t w, uint32_t h)
{
	uint8_t color[4];
	for (unsigned i = 0; i < 4; ++i) {
		unsigned v = block[8 + 2*i] | (unsigned(block[9 + 2*i]) << 8);
		color[i] = uint8_t((v + 128) / 257);
	}
	for (uint32_t y = 0; y < h; ++y)
		for (uint32_t x = 0; x < w; ++x)
			memcpy(out + y * stride + 4*x, color, 4);
}

// In LDR mode every invalid texel becomes opaque magenta. Only a
// complete block without that color can skip the metadata query. Cropped
// blocks may have an invalid partition entirely outside the output.
bool possible_error(const uint8_t* pixels, size_t stride, unsigned w, unsigned h)
{
	for (unsigned y = 0; y < h; ++y)
		for (unsigned x = 0; x < w; ++x)
			if (!memcmp(pixels + y*stride + 4*x, "\xff\0\xff\xff", 4))
				return true;
	return false;
}

struct Decoder {
	unsigned width = 0, height = 0;
	astcenc_profile mode = ASTCENC_PRF_LDR;
	astcenc_context* ctx = nullptr;
	~Decoder() { if (ctx) astcenc_context_free(ctx); }
};
}

dtc_status dtc_astc_decode_ex(const uint8_t* data, size_t len, uint32_t bw,
                              uint32_t bh, uint32_t w, uint32_t h, int flags,
                              uint8_t* out, dtc_decode_report* report)
try
{
	if (report)
		*report = {};
	if (!data || !out || !w || !h || !dtc_astc_footprint_valid(bw, bh))
		return DTC_E_ARG;
	if (uint64_t(w) * h > SIZE_MAX / 4)
		return DTC_E_OVERFLOW;
	const size_t nx = 1 + (w - 1) / bw;
	const size_t count = nx * (1 + (h - 1) / bh);
	if (count > len / 16)
		return DTC_E_TRUNCATED;

	// A context owns mutable decompression state. Keep just the most
	// recent configuration on each calling thread.
	static thread_local Decoder decoder;
	auto profile = flags & DTC_SRGB ? ASTCENC_PRF_LDR_SRGB : ASTCENC_PRF_LDR;
	if (!decoder.ctx || decoder.width != bw || decoder.height != bh || decoder.mode != profile) {
		astcenc_config config;
		astcenc_context* next = nullptr;
		if (astcenc_config_init(profile, bw, bh, 1, ASTCENC_PRE_FASTEST,
		        ASTCENC_FLG_DECOMPRESS_ONLY | ASTCENC_FLG_USE_DECODE_UNORM8,
		        &config) != ASTCENC_SUCCESS ||
		    astcenc_context_alloc(&config, 1, &next, nullptr) != ASTCENC_SUCCESS)
			return DTC_E_UNSUPPORTED;
		if (decoder.ctx)
			astcenc_context_free(decoder.ctx);
		decoder.ctx = next;
		decoder.width = bw;
		decoder.height = bh;
		decoder.mode = profile;
	}

	void* slice = out;
	astcenc_image image{w, h, 1, ASTCENC_TYPE_U8, &slice};
	const astcenc_swizzle rgba{ASTCENC_SWZ_R, ASTCENC_SWZ_G, ASTCENC_SWZ_B, ASTCENC_SWZ_A};
	if (astcenc_decompress_image(decoder.ctx, data, count * 16, &image, &rgba, 0)
	    != ASTCENC_SUCCESS)
		return DTC_E_CORRUPT;

	size_t errors = 0;
	for (size_t i = 0; i < count && (report || (flags & DTC_COMPAT)); ++i) {
		const uint8_t* b = data + 16*i;
		uint32_t x = uint32_t(i % nx) * bw, y = uint32_t(i / nx) * bh;
		const size_t stride = size_t(w) * 4;
		uint8_t* pixels = out + y * stride + size_t(x) * 4;
		if ((flags & DTC_COMPAT) && b[0] == 0xfc && (b[1] & 3) == 1) {
			constant(b, pixels, stride, w-x < bw ? w-x : bw, h-y < bh ? h-y : bh);
		} else if (report && (w-x < bw || h-y < bh || possible_error(pixels, stride, bw, bh))) {
			astcenc_block_info info;
			if (astcenc_get_block_info(decoder.ctx, b, &info) != ASTCENC_SUCCESS)
				return DTC_E_UNSUPPORTED;
			errors += invalid(info, b);
		}
	}
	if (report)
		*report = {count, errors};
	return DTC_OK;
}

catch (...) {
	// Never propagate an upstream allocation exception through the C API.
	return DTC_E_UNSUPPORTED;
}

dtc_status dtc_astc_decode(const uint8_t* data, size_t len, uint32_t bw,
                           uint32_t bh, uint32_t w, uint32_t h, int flags, uint8_t* out)
{
	return dtc_astc_decode_ex(data, len, bw, bh, w, h, flags, out, nullptr);
}

dtc_status dtc_astc_decode_block(const uint8_t block[16], uint32_t bw, uint32_t bh,
                                 int flags, uint8_t* out, int* error)
{
	dtc_decode_report report;
	auto status = dtc_astc_decode_ex(block, 16, bw, bh, bw, bh, flags, out,
	                                 error ? &report : nullptr);
	if (status == DTC_OK && error)
		*error = int(report.error_blocks);
	return status;
}
