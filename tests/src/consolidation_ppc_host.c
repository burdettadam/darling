/* SPDX-License-Identifier: GPL-3.0-or-later
 * Smoke-test the portable algorithms using a real big-endian 32-bit ABI.
 * This is not a Darwin/PPC guest test: the ELF probe runs under QEMU user.
 */
#include "../../src/frameworks/ApplicationServices/QD/src/QDRegionMath.h"
#include "../../src/frameworks/ApplicationServices/QD/src/QDRasterBackend.h"
#include "../../src/frameworks/CoreMedia/src/CMTimeWide.h"
#include "../../src/frameworks/CoreVideo/src/CVPlaneLayout.h"
#include "../../src/include/darling/icns_container.h"
#include "../../src/tools/entitlements/der-length.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#ifndef DARLING_CROSS_SMOKE_LOCAL
#if __BYTE_ORDER__ != __ORDER_BIG_ENDIAN__ || UINTPTR_MAX != UINT32_MAX
#error Expected a 32-bit big-endian target
#endif
#endif
#if QD_RASTER_NATIVE
#error PPC must use a portable raster backend
#endif

int main(void) {
	IRect a={0,0,2,2},b={0,2,2,4},*out=NULL;
	int32_t n=0;
	assert(combine(&a,1,&b,1,OpUnion,&out,&n) && n==1);
	assert(out[0].top==0 && out[0].left==0 && out[0].bottom==2 && out[0].right==4);
	free(out);
	assert(combine(&a,1,&b,1,OpSect,&out,&n) && n==0);
	free(out);

	uint8_t src[32]={0},dst[32]={0};
	const uint8_t pixel[]={0x12,0x34,0x56,0x78};
	assert(qd_raster_fill(src,sizeof(src),16,4,1,0,2,2,pixel));
	assert(qd_raster_copy(dst,sizeof(dst),16,0,0,src,sizeof(src),16,1,0,4,2,2));
	for(size_t row=0;row<2;++row) for(size_t col=0;col<2;++col)
		assert(!memcmp(dst+row*16+col*4,pixel,4));

	wide_t w=wide_mul(UINT64_MAX,UINT32_MAX);
	assert(w.hi==UINT64_C(0xfffffffe) && w.lo==UINT64_C(0xffffffff00000001));
	uint32_t rem;
	wide_t q=wide_div(w,UINT32_MAX,&rem);
	assert(!q.hi && q.lo==UINT64_MAX && !rem);
	assert(wide_cmp(w,q)>0);
	struct wide_scale_parts parts;
	int64_t value;
	assert(wide_scale(INT64_MIN,false,1,1,&parts));
	assert(wide_finish_signed(&parts,false,&value) && value==INT64_MIN);
	assert(!wide_scale(INT64_MIN,true,1,1,&parts));

	size_t bytes[]={1,2},sub[]={1,2},total=0;
	struct __CVPlane planes[2];
	assert(darling_cv_layout(641,481,64,2,bytes,sub,sub,planes,&total));
	assert(planes[1].width==321 && planes[1].height==241 && planes[1].bytesPerRow==704);
	assert(!darling_cv_layout(SIZE_MAX,2,64,2,bytes,sub,sub,planes,&total));

	struct darling_icns_buffer family={0},plane={0};
	uint8_t samples[]={1,1,1,2,3,4,9,9,9},decoded[9];
	assert(darling_icns_pack_plane(&plane,samples,sizeof(samples),1));
	assert(darling_icns_unpack_plane(plane.data,plane.data+plane.len,decoded,sizeof(decoded),1)==plane.data+plane.len);
	assert(!memcmp(samples,decoded,sizeof(samples)));
	assert(darling_icns_begin(&family) && darling_icns_add(&family,0x69633034,plane.data,plane.len));
	assert(darling_icns_finish(&family) && darling_icns_validate(family.data,family.len)==family.len);
	free(plane.data); free(family.data);

	uint8_t encoded[132]={0};
	size_t prefix=darling_der_encode_length(130,encoded),len,consumed;
	assert(prefix==2 && encoded[0]==0x81 && encoded[1]==130);
	assert(darling_der_decode_length(encoded,sizeof(encoded),&len,&consumed) && len==130 && consumed==2);
	assert(!darling_der_decode_length(encoded,sizeof(encoded)-1,&len,&consumed));
	#ifdef DARLING_CROSS_SMOKE_LOCAL
	puts("PASS: locally forced portable smoke test");
#else
	puts("PASS: portable big-endian geometry, raster, time, plane layout, ICNS and DER");
#endif
}
