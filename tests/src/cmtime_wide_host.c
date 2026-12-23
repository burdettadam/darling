/* SPDX-License-Identifier: GPL-3.0-or-later
 * cc -std=c11 tests/src/cmtime_wide_host.c -o /tmp/cmwide && /tmp/cmwide
 * cc -std=c11 -DDARLING_CMTIME_FORCE_PORTABLE tests/src/cmtime_wide_host.c -o /tmp/cmwide32 && /tmp/cmwide32
 */
#include "../../src/frameworks/CoreMedia/src/CMTimeWide.h"
#include <assert.h>
#include <stdio.h>
static uint64_t rnd(void) {
	static uint64_t s=123456789;s^=s<<13;s^=s>>7;s^=s<<17;return s;
}
static __uint128_t value(wide_t w) {return ((__uint128_t)w.hi<<64)|w.lo;}
int main(void) {
	for (int i=0;i<100000;i++) {
		uint64_t a=rnd();uint32_t b=(uint32_t)rnd(),d=(uint32_t)rnd()|1;
		__uint128_t expected=(__uint128_t)a*b;
		wide_t x=wide_mul(a,b);
		assert(value(x)==expected);
		uint32_t rem;
		wide_t q=wide_div(x,d,&rem);
		assert(value(q)==expected/d && rem==expected%d);
		wide_t y={rnd(),rnd()}; __uint128_t l=value(q),r=value(y);
		assert(wide_cmp(q,y)==(l>r)-(l<r));
	}
	wide_t x=wide_mul(UINT64_MAX,UINT32_MAX);uint32_t rem;
	assert(value(x)==(__uint128_t)UINT64_MAX*UINT32_MAX);
	assert(value(wide_div(x,1,&rem))==value(x)&&rem==0);
	puts("PASS: 100000 wide-arithmetic cases");
}
