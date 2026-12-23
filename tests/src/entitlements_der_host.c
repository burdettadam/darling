/* SPDX-License-Identifier: GPL-3.0-only
 * Host qualification: compile once with and once without
 * -DDARLING_ENTITLEMENTS_TASN1_PATH='"libtasn1.so.6"'.
 */
#include "../../src/tools/entitlements/der-length.h"
#include "../../src/tools/entitlements/entitlements-der.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(void) {
	for (size_t n=0;n<65537;n+= (n<256?1:257)) {
		uint8_t len[1+sizeof(size_t)];
		size_t prefix=darling_der_encode_length(n,len),decoded=0,used=0;
		assert(prefix && prefix<=sizeof(len));
		uint8_t *bytes=calloc(prefix+n,1);assert(bytes);
		memcpy(bytes,len,prefix);
		assert(darling_der_decode_length(bytes,prefix+n,&decoded,&used));
		assert(decoded==n && used==prefix);
		if(n) assert(!darling_der_decode_length(bytes,prefix+n-1,&decoded,&used));
		free(bytes);
	}
	uint8_t invalid[]={0x80,0}, truncated[]={0x82,0x01};
	size_t n,p;
	assert(!darling_der_decode_length(invalid,sizeof(invalid),&n,&p));
	assert(!darling_der_decode_length(truncated,sizeof(truncated),&n,&p));
	for (size_t size=0;size<2048;++size) {
		char text[2048];memset(text,'x',size);text[size]=0;
		struct ent_member m[]={{"text",{.kind=ENT_STRING,.string=text}},{"integer",{.kind=ENT_INT,.integer=(int64_t)size-1024}}};
		struct ent_value root={.kind=ENT_DICT,.members=m,.count=2},out;
		uint8_t *data;size_t length;const char *error=NULL;
		assert(!ent_der_encode(&root,&data,&length,&error));
		assert(ent_der_decode(data,length,&out)==ENT_DER_OK);
		ent_value_free(&out);
		assert(ent_der_decode(data,length-1,&out)!=ENT_DER_OK);
		free(data);
	}
	puts("PASS: DER lengths and 2048 entitlement round trips");
}
