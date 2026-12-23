/* SPDX-License-Identifier: GPL-3.0-or-later
 * Host differential qualification:
 * cc -O2 -std=c11 tests/src/qd_region_math_host.c -ldl -pthread -o /tmp/qd-region-math
 * /tmp/qd-region-math
 */
#if !defined(__APPLE__)
#define QD_REGION_CAIRO_PATH "libcairo.so.2"
#endif
#include "../../src/frameworks/ApplicationServices/QD/src/QDRegionMath.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
static uint32_t next_u32(void) {
	static uint32_t state = 0x12345678;
	state ^= state << 13; state ^= state >> 17; state ^= state << 5;
	return state;
}
static void fill(IRect* list, int count) {
	for (int i = 0; i < count; i++) {
		int x = (int)(next_u32()%101)-50, y = (int)(next_u32()%101)-50;
		list[i] = (IRect){y,x,y+(int)(next_u32()%20)+1,x+(int)(next_u32()%20)+1};
	}
}
static int contains(const IRect *r,int32_t count,int x,int y) {
	for (int32_t k=0;k<count;++k)
		if(r[k].left<=x && x<r[k].right && r[k].top<=y && y<r[k].bottom) return 1;
	return 0;
}
int main(void) {
	for (int trial = 0; trial < 5000; ++trial) {
		IRect a[20], b[20]; int na = next_u32()%20, nb = next_u32()%20;
		fill(a,na); fill(b,nb);
		for (int op = OpUnion; op <= OpXor; ++op) {
			IRect *native, *portable; int32_t nn,np;
			#if !defined(QD_REGION_FORCE_PORTABLE)
			assert(combineCairo(a,na,b,nb,(RegionOp)op,&native,&nn)==1);
#else
			assert(combine(a,na,b,nb,(RegionOp)op,&native,&nn));
#endif
			assert(combinePortable(a,na,b,nb,(RegionOp)op,&portable,&np));
			// Independent point-membership oracle works on forced portable builds.
			for (int point=0;point<20;++point) {
				int x=(int)(next_u32()%151)-65,y=(int)(next_u32()%151)-65;
				int expected=wanted((RegionOp)op,contains(a,na,x,y),contains(b,nb,x,y));
				assert(contains(native,nn,x,y)==expected);
			}
			assert(nn==np && (!nn || !memcmp(native,portable,(size_t)nn*sizeof(IRect))));
			free(native); free(portable);
		}
	}
	IRect extreme[]={{0,INT32_MIN,1,INT32_MIN+1},{0,INT32_MAX-1,1,INT32_MAX}};
	IRect* out; int32_t count;
	assert(combine(extreme,2,NULL,0,OpUnion,&out,&count) && count==2);
	free(out);
	assert(!combine(NULL,1,NULL,0,OpUnion,&out,&count));
	assert(!combine(NULL,0,NULL,0,(RegionOp)99,&out,&count));
	puts("PASS: 20000 region operations, 400000 point checks and boundary fixtures");
	return 0;
}
