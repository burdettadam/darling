/* SPDX-License-Identifier: GPL-3.0-or-later
 * cc -std=c11 -Wall -Wextra -Werror tests/src/icns_container_host.c -o /tmp/icns-test
 */
#include "../../src/include/darling/icns_container.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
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
	assert(darling_icns_family_size(b.data,b.len) == 28);
	size_t off=8;
	struct darling_icns_element e;
	assert(darling_icns_next(b.data,b.len,&off,&e)==1 && e.type==0x69637034 &&
		e.size==sizeof(sample) && !memcmp(e.data,sample,sizeof(sample)));
	assert(darling_icns_next(b.data,b.len,&off,&e)==1 && e.type==0x69633037 && e.size==0);
	assert(darling_icns_next(b.data,b.len,&off,&e)==0);
	assert(!darling_icns_family_size(b.data,b.len-1));
	darling_icns_write32(b.data+12,7); off=8;
	assert(darling_icns_next(b.data,b.len,&off,&e)==-1);
	free(b.data);
	puts("PASS: shared ICNS writer/reader, overflow and malformed input");
}
