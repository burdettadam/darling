// SPDX-License-Identifier: GPL-3.0-only
#include "texturecodec/texturecodec.h"
#include <cstdio>
#include <random>
#include <vector>

extern "C" dtc_status reference_decode_ex(const uint8_t*, size_t, uint32_t,
	uint32_t, uint32_t, uint32_t, int, uint8_t*, dtc_decode_report*);

int main()
{
	std::mt19937 rng(123);
	unsigned failures = 0, total = 0;
	for (unsigned x = 4; x <= 12; ++x)
	for (unsigned y = 4; y <= 12; ++y) {
		if (!dtc_astc_footprint_valid(x, y))
			continue;
		unsigned w = x * 100 - 1, h = y * 100 - 2;
		std::vector<uint8_t> data(10000 * 16), a(w*h*4), b(a.size());
		for (auto& byte : data)
			byte = uint8_t(rng());
		// Legal and malformed constant blocks, including the clipped corner.
		for (unsigned i : {0u, 1u, 9999u}) {
			auto p = data.data() + i * 16;
			p[0] = 0xfc;
			for (int j = 1; j < 8; ++j)
				p[j] = i == 1 ? 1 : 0xff;
			p[1] &= 0xfd;
		}
		for (int f = 0; f < 4; ++f) {
			dtc_decode_report ra{}, rb{};
			if (reference_decode_ex(data.data(), data.size(), x,y,w,h,f,a.data(),&ra) ||
			    dtc_astc_decode_ex(data.data(), data.size(), x,y,w,h,f,b.data(),&rb) ||
			    a != b || ra.blocks != rb.blocks || ra.error_blocks != rb.error_blocks) {
				printf("%ux%u flags %d pixels_equal=%d errors=%llu/%llu\n", x,y,f,a==b,
				       (unsigned long long)ra.error_blocks, (unsigned long long)rb.error_blocks);
				++failures;
			}
			++total;
		}
	}
	dtc_decode_report report{1,1};
	uint8_t block[16]{}, out[64]{};
	if (dtc_astc_decode_ex(block,15,4,4,4,4,0,out,&report) != DTC_E_TRUNCATED ||
	    report.blocks || report.error_blocks ||
	    dtc_astc_decode(block,16,4,4,UINT32_MAX,UINT32_MAX,0,out) != DTC_E_OVERFLOW ||
	    dtc_astc_decode(block,16,4,3,4,4,0,out) != DTC_E_ARG)
		return 1;
	int error = 0;
	if (dtc_astc_decode_block(block,4,4,0,out,&error) || !error)
		return 1;
	printf("%u images, %u mismatches\n", total, failures);
	return failures != 0;
}
