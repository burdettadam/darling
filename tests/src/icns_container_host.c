/* SPDX-License-Identifier: GPL-3.0-or-later
 * cc -std=c11 -Wall -Wextra -Werror tests/src/icns_container_host.c -o /tmp/icns-test
 */
#include "../../src/include/darling/icns_container.h"
#include <assert.h>
#include <stdio.h>
static void test_planes(void) {
	uint32_t rng=1;
	for (size_t n=1; n<=520; ++n) {
		uint8_t src[520*4], dst[520*4];
		memset(src,0x35,sizeof(src));
		memset(dst,0x35,sizeof(dst));
		for (size_t i=0;i<n;++i) {
			rng=rng*1664525u+1013904223u;
			src[i*4]=(i/17)%2 ? rng>>24 : 9;
		}
		struct darling_icns_buffer b={0};
		assert(darling_icns_pack_plane(&b,src,n,4));
		assert(darling_icns_unpack_plane(b.data,b.data+b.len,dst,n,4)==b.data+b.len);
		assert(!memcmp(src,dst,sizeof(src)));
		for(size_t i=0;i<b.len;++i)
			assert(!darling_icns_unpack_plane(b.data,b.data+i,dst,n,4));
		free(b.data);
	}
	const uint8_t overrun[]={255,7};
	uint8_t dst[130]={0};
	assert(!darling_icns_unpack_plane(overrun,overrun+2,dst,4,1));
	assert(!darling_icns_unpack_plane(overrun,overrun+1,dst,130,1));
}
int main(void) {
	test_planes();
	struct darling_icns_buffer b = {0};
	const uint8_t sample[] = {0,1,0xff,2};
	assert(darling_icns_begin(&b));
	assert(darling_icns_add(&b,0x69637034,sample,sizeof(sample)));
	assert(darling_icns_add(&b,0x69633037,NULL,0));
	size_t original = b.len;
	assert(!darling_icns_add(&b,0,sample,UINT32_MAX));
	assert(b.len == original);
	assert(!darling_icns_add(&b,0,NULL,1) && b.len == original);
	assert(darling_icns_finish(&b));
	assert(darling_icns_validate(b.data,b.len) == 28);
	size_t off=8;
	struct darling_icns_element e;
	assert(darling_icns_next(b.data,b.len,&off,&e)==1 && e.type==0x69637034 &&
		e.size==sizeof(sample) && !memcmp(e.data,sample,sizeof(sample)));
	assert(darling_icns_next(b.data,b.len,&off,&e)==1 && e.type==0x69633037 && e.size==0);
	assert(darling_icns_next(b.data,b.len,&off,&e)==0);
	assert(!darling_icns_family_size(b.data,b.len-1));
	darling_icns_write32(b.data+12,7); off=8;
	assert(darling_icns_next(b.data,b.len,&off,&e)==-1);
	assert(!darling_icns_validate(b.data,b.len));
	free(b.data);
	puts("PASS: shared ICNS writer/reader, 520 RLE round trips, overflow and malformed input");
}
