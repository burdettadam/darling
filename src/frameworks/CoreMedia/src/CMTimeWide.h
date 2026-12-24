/* SPDX-License-Identifier: GPL-3.0-or-later
 * Copyright (C) 2019 Lubos Dolezel
 * Exact wide arithmetic extracted from Darling's CMTime implementation.
 * The portable route is exercised on host compilers as well as i386.
 */
#ifndef DARLING_CMTIME_WIDE_H
#define DARLING_CMTIME_WIDE_H
#include <stdint.h>
#include <stdbool.h>

// Exact arithmetic on 96 bit intermediates is done with this small unsigned
// type: the i386 slice of the framework has no 128-bit integers.
typedef struct {
	uint64_t hi;
	uint64_t lo;
} wide_t;

// On targets with a native wide integer, let the compiler/runtime own
// multiplication, division and comparison. Keep the portable implementation
// for i386 and any compiler without this type; no FFmpeg dependency is needed
// just to express integer arithmetic.
#if defined(__SIZEOF_INT128__) && !defined(DARLING_CMTIME_FORCE_PORTABLE)
static inline __uint128_t as_native(wide_t n)
{
	return ((__uint128_t)n.hi << 64) | n.lo;
}

static inline wide_t from_native(__uint128_t n)
{
	return (wide_t){ (uint64_t)(n >> 64), (uint64_t)n };
}

static inline wide_t wide_mul(uint64_t a, uint32_t b)
{
	return from_native((__uint128_t)a * b);
}

static inline wide_t wide_div(wide_t n, uint32_t d, uint32_t* rem)
{
	__uint128_t value = as_native(n);
	*rem = (uint32_t)(value % d);
	return from_native(value / d);
}

static inline int wide_cmp(wide_t a, wide_t b)
{
	__uint128_t l = as_native(a), r = as_native(b);
	return (l > r) - (l < r);
}
#else
static inline wide_t wide_mul(uint64_t a, uint32_t b)
{
	uint64_t p0 = (a & 0xffffffffu) * b;
	uint64_t p1 = (a >> 32) * b;
	uint64_t mid = (p0 >> 32) + (p1 & 0xffffffffu);
	wide_t r;
	r.lo = (p0 & 0xffffffffu) | (mid << 32);
	r.hi = (p1 >> 32) + (mid >> 32);
	return r;
}

// Divides n by d (d != 0), returning the quotient and storing the remainder.
static inline wide_t wide_div(wide_t n, uint32_t d, uint32_t* rem)
{
	uint32_t limbs[4] = { (uint32_t) (n.hi >> 32), (uint32_t) n.hi, (uint32_t) (n.lo >> 32), (uint32_t) n.lo };
	uint64_t r = 0;
	for (int i = 0; i < 4; i++) {
		uint64_t cur = (r << 32) | limbs[i];
		limbs[i] = (uint32_t) (cur / d);
		r = cur % d;
	}
	*rem = (uint32_t) r;
	wide_t q;
	q.hi = ((uint64_t) limbs[0] << 32) | limbs[1];
	q.lo = ((uint64_t) limbs[2] << 32) | limbs[3];
	return q;
}

static inline int wide_cmp(wide_t a, wide_t b)
{
	if (a.hi != b.hi)
		return a.hi < b.hi ? -1 : 1;
	if (a.lo != b.lo)
		return a.lo < b.lo ? -1 : 1;
	return 0;
}

#endif

/* Numeric rescaling is independent of the CMTime rounding policy. Keep the
 * exact quotient and remainder in one checked representation. */
static inline uint64_t magnitude(int64_t value) {
	return value < 0 ? 0-(uint64_t)value : (uint64_t)value;
}
struct wide_scale_parts {
	uint64_t magnitude, limit;
	uint32_t remainder;
	bool negative;
};
static inline bool wide_scale(int64_t value,bool negate,uint32_t mul,uint32_t divisor,
		struct wide_scale_parts *out) {
	if (!divisor) return false;
	struct wide_scale_parts p;
	p.negative=(value<0)!=negate && value!=0;
	p.limit=p.negative ? UINT64_C(0x8000000000000000) : UINT64_C(0x7fffffffffffffff);
	wide_t q=wide_div(wide_mul(magnitude(value),mul),divisor,&p.remainder);
	if(q.hi || q.lo>p.limit) return false;
	p.magnitude=q.lo;
	*out=p;
	return true;
}
static inline bool wide_finish_signed(const struct wide_scale_parts *p,bool bump,int64_t *out) {
	if(p->magnitude>p->limit || (bump && p->magnitude==p->limit)) return false;
	uint64_t m=p->magnitude+(bump?1:0);
	*out=p->negative ? (m==UINT64_C(0x8000000000000000) ? INT64_MIN : -(int64_t)m) : (int64_t)m;
	return true;
}
#endif
