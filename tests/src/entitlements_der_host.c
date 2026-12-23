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
static void test_length_prefixes(void) {
	uint8_t bytes[1024]={0};
	size_t length,used;
	// Independent reference from the existing definite-length policy:
	// support leading zero length octets as long as the value fits.
	for (unsigned tag=0;tag<256;++tag) {
		for (unsigned trial=0;trial<100;++trial) {
			bytes[0]=(uint8_t)tag;
			size_t n=tag<128?0:tag&127;
			memset(bytes+1,0,sizeof(bytes)-1);
			if(n && n<=sizeof(size_t)) bytes[n]=(uint8_t)trial;
			size_t available=1+(trial*17u)%1023;
			bool expected=tag<128 ? tag<=available-1 :
				n && n<=sizeof(size_t) && n<available && trial<=available-n-1;
			size_t expected_length=tag<128?tag:trial;
			bool result=darling_der_decode_length(bytes,available,&length,&used);
			assert(result==expected);
			if(result) assert(used==n+1 && length==expected_length);
		}
	}
	uint8_t encoded[1+sizeof(size_t)];
	size_t n=darling_der_encode_length(SIZE_MAX,encoded);
	assert(n==sizeof(encoded) && encoded[0]==(0x80|sizeof(size_t)));
	for(size_t i=1;i<n;++i) assert(encoded[i]==0xff);
}
int main(void) {
#ifdef DARLING_ENTITLEMENTS_TASN1_PATH
	pthread_once(&derLibraryOnce,bindDerLibrary);
	assert(derLengthEncode && derLengthDecode); // reject silent native fallback
#endif
	test_length_prefixes();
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
	puts("PASS: 25600 DER prefix cases, extreme lengths and 2048 entitlement round trips");
}
