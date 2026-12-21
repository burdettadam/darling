// SPDX-License-Identifier: GPL-3.0-only
#include "texturecodec/texturecodec.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <vector>
int main(int argc, char** argv)
{
	if (argc < 2) return 1;
	for (int i = 1; i < argc; ++i) {
		FILE* f = fopen(argv[i], "rb");
		if (!f) return 1;
		uint8_t header[16];
		dtc_astc_header h;
		if (fread(header,1,16,f) != 16 || dtc_astc_file_parse_2d(header,16,&h))
			return 1;
		unsigned bw = h.block_w, bh = h.block_h;
		size_t n = ((h.width+bw-1)/bw)*((h.height+bh-1)/bh);
		std::vector<uint8_t> blocks(n*16);
		if (fread(blocks.data(),16,n,f) != n) return 1;
		fclose(f);
		for (unsigned w : {h.width, 1024u}) {
			unsigned height = w == h.width ? h.height : w;
			size_t count = ((w+bw-1)/bw)*((height+bh-1)/bh);
			std::vector<uint8_t> data(count*16), pixels(w*height*4);
			for (size_t j = 0; j < data.size(); ++j) data[j] = blocks[j % blocks.size()];
			unsigned reps = w == 1024 ? 2 : 20;
			double times[7];
			for (auto& time : times) {
				auto start = std::chrono::steady_clock::now();
				for (unsigned rep = 0; rep < reps; ++rep) {
					dtc_decode_report r;
					if (dtc_astc_decode_ex(data.data(),data.size(),bw,bh,w,height,
					    DTC_SRGB | DTC_COMPAT,pixels.data(),&r) || r.error_blocks || r.blocks != count)
						return 1;
				}
				time = std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count()/reps;
			}
			std::sort(times,times+7);
			printf("%ux%u %ux%u %.2f us/image\n",bw,bh,w,height,times[3]);
		}
	}
}
