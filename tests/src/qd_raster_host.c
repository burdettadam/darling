/* SPDX-License-Identifier: GPL-3.0-or-later
 * cc -O2 -std=c11 tests/src/qd_raster_host.c -ldl -pthread -o /tmp/qd-raster
 */
#if !defined(__APPLE__)
#define QD_RASTER_PIXMAN_PATH "libpixman-1.so.0"
#endif
#include "../../src/frameworks/ApplicationServices/QD/src/QDRasterBackend.h"
#include <assert.h>
#include <stdio.h>
static uint32_t rng(void) {
	static uint32_t s=42;s^=s<<13;s^=s>>17;s^=s<<5;return s;
}
int main(void) {
#if QD_RASTER_NATIVE
	pthread_once(&qd_pixman_once,qd_bind_pixman);
	assert(qd_pixman_fill && qd_pixman_blt); // do not silently qualify a fallback
	// Check that the installed direct ABI accepts an aligned native fill and blit,
	// rather than merely returning non-null function pointers.
	uint32_t native_src[4] = {0}, native_dst[4] = {0};
	assert(qd_pixman_fill(native_src, 2, 32, 0, 0, 2, 2, 0x11223344));
	for (size_t i=0;i<4;++i) assert(native_src[i]==0x11223344);
	assert(qd_pixman_blt(native_src,native_dst,2,2,32,32,0,0,0,0,2,2));
	assert(!memcmp(native_src,native_dst,sizeof(native_src)));
#endif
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
	uint8_t unaligned[128], expected_unaligned[128];
	memset(unaligned,0x55,sizeof(unaligned)); memcpy(expected_unaligned,unaligned,sizeof(unaligned));
	const uint8_t v[]={1,2,3,4};
	for (size_t row=1;row<4;++row)
		for (size_t col=2;col<5;++col) memcpy(expected_unaligned+1+row*13+col*2,v,2);
	assert(qd_raster_fill(unaligned+1,sizeof(unaligned)-1,13,2,2,1,3,3,v));
	assert(!memcmp(unaligned,expected_unaligned,sizeof(unaligned)));
	assert(!qd_raster_fill(unaligned,sizeof(unaligned),13,2,5,0,2,1,v));
	assert(!qd_raster_fill(unaligned,sizeof(unaligned),13,2,0,0,1,1,NULL));
	puts("PASS: 3000 fills, 3000 same-format copies, unaligned fallback and rejected unsafe rectangles");
}
