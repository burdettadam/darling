/* SPDX-License-Identifier: GPL-3.0-or-later
 * cc -O2 -std=c11 tests/src/qd_raster_host.c -ldl -pthread -o /tmp/qd-raster
 */
#define QD_RASTER_PIXMAN_PATH "libpixman-1.so.0"
#include "../../src/frameworks/ApplicationServices/QD/src/QDRasterBackend.h"
#include <assert.h>
#include <stdio.h>
static uint32_t rng(void) {
	static uint32_t s=42;s^=s<<13;s^=s>>17;s^=s<<5;return s;
}
int main(void) {
	uint32_t source[512], dst[512], expected[512];
	for (unsigned bytes=1;bytes<=4;bytes*=2) {
		size_t stride=32*bytes;
		for (int i=0;i<1000;++i) {
			int x=rng()%16,y=rng()%5,w=1+rng()%16,h=1+rng()%5;
			uint8_t value[4]={(uint8_t)rng(),(uint8_t)rng(),(uint8_t)rng(),(uint8_t)rng()};
			memset(dst,0x6d,sizeof(dst)); memcpy(expected,dst,sizeof(dst));
			for (int j=0;j<h;++j) for (int k=0;k<w;++k)
				memcpy((uint8_t*)expected+(y+j)*stride+(x+k)*bytes,value,bytes);
			assert(qd_raster_fill(dst,sizeof(dst),stride,bytes,x,y,w,h,value));
			assert(!memcmp(dst,expected,sizeof(dst)));
			for (size_t k=0;k<sizeof(source)/sizeof(source[0]);k++) source[k]=rng();
			memset(dst,0x6d,sizeof(dst)); memcpy(expected,dst,sizeof(dst));
			for (int j=0;j<h;++j)
				memcpy((uint8_t*)expected+(y+j)*stride+x*bytes,(uint8_t*)source+j*stride,w*bytes);
			assert(qd_raster_copy(dst,sizeof(dst),stride,x,y,source,sizeof(source),stride,0,0,bytes,w,h));
			assert(!memcmp(dst,expected,sizeof(dst)));
		}
	}
	assert(!qd_raster_copy(dst,sizeof(dst),128,0,0,dst,sizeof(dst),128,0,0,4,2,2));
	assert(!qd_raster_fill(dst,16,128,4,0,0,1,1,(const uint8_t[]){0,0,0,0}));
	puts("PASS: 3000 native fills, 3000 same-format copies and rejected unsafe rectangles");
}
