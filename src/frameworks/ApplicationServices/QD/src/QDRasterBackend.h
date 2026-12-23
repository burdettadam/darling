/* SPDX-License-Identifier: GPL-3.0-or-later
 * Native raster operations use public Pixman APIs. Classic metadata, pattern,
 * masking and transfer-mode semantics are kept in QuickDraw.
 */
#ifndef DARLING_QD_RASTER_BACKEND_H
#define DARLING_QD_RASTER_BACKEND_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <limits.h>

#define QD_RASTER_NATIVE 0
#if !defined(QD_RASTER_FORCE_PORTABLE) && !defined(__BIG_ENDIAN__) && (!defined(__BYTE_ORDER__) || __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__)
#undef QD_RASTER_NATIVE
#define QD_RASTER_NATIVE 1
#include <dlfcn.h>
#include <pthread.h>
#ifndef QD_RASTER_PIXMAN_PATH
#define QD_RASTER_PIXMAN_PATH "/usr/lib/native/libqd_pixman.dylib"
#define QD_RASTER_REQUIRE_WRAPPER 1
#endif
static pthread_once_t qd_pixman_once = PTHREAD_ONCE_INIT;
static int (*qd_pixman_fill)(uint32_t*,int,int,int,int,int,int,uint32_t);
static int (*qd_pixman_blt)(uint32_t*,uint32_t*,int,int,int,int,int,int,int,int,int,int);
static void qd_bind_pixman(void) {
	void *lib = dlopen(QD_RASTER_PIXMAN_PATH, RTLD_LOCAL | RTLD_NOW);
	if (!lib) return;
#ifdef QD_RASTER_REQUIRE_WRAPPER
	int (*available)(void) = (int (*)(void))dlsym(lib, "darling_pixman_available");
	if (!available || !available()) { dlclose(lib); return; }
#endif
	*(void **)&qd_pixman_fill = dlsym(lib,"pixman_fill");
	*(void **)&qd_pixman_blt = dlsym(lib,"pixman_blt");
	if (!qd_pixman_fill && !qd_pixman_blt) dlclose(lib);
}
#endif

static int qd_raster_valid(const void *pixels,size_t len,size_t stride,unsigned bytes,
		int x,int y,int w,int h) {
	if (!pixels || !stride || (bytes != 1 && bytes != 2 && bytes != 4) ||
	    x < 0 || y < 0 || w <= 0 || h <= 0) return 0;
	return (uint64_t)(unsigned)x + (unsigned)w <= stride / bytes &&
	       (uint64_t)(unsigned)y + (unsigned)h <= len / stride;
}
static int qd_raster_fill(void *pixels,size_t len,size_t stride,unsigned bytes,
		int x,int y,int w,int h,const uint8_t value[4]) {
	if (!value || !qd_raster_valid(pixels,len,stride,bytes,x,y,w,h)) return 0;
#if QD_RASTER_NATIVE
	if (!((uintptr_t)pixels & 3) && !(stride & 3) && stride / 4 <= INT_MAX) {
		pthread_once(&qd_pixman_once,qd_bind_pixman);
		uint32_t word = 0; memcpy(&word,value,bytes);
		if (qd_pixman_fill && qd_pixman_fill((uint32_t*)pixels,(int)(stride/4),bytes*8,x,y,w,h,word))
			return 1;
	}
#endif
	// Identical semantics for unsupported layouts or missing native libraries.
	// Bound each row before writing; for one-byte pixels use libc directly.
	for (int row=0; row<h; ++row) {
		uint8_t *out=(uint8_t*)pixels+((size_t)y+row)*stride+(size_t)x*bytes;
		if (bytes == 1) memset(out,value[0],(size_t)w);
		else for (int col=0; col<w; ++col) memcpy(out+(size_t)col*bytes,value,bytes);
	}
	return 1;
}
// Copy an unscaled same-format rectangle only if source and destination
// allocations are disjoint. The caller already handles same-port snapshots.
// memcpy is a safe fast fallback when the native API declines a layout.
static int qd_raster_copy(void *dst,size_t dlen,size_t ds, int dx,int dy,
		const void *src,size_t slen,size_t ss,int sx,int sy,unsigned bytes,int w,int h) {
	if (!qd_raster_valid(dst,dlen,ds,bytes,dx,dy,w,h) ||
	    !qd_raster_valid(src,slen,ss,bytes,sx,sy,w,h)) return 0;
	uintptr_t a=(uintptr_t)src,b=(uintptr_t)dst;
	if ((a <= b && b-a < slen) || (b <= a && a-b < dlen)) return 0;
#if QD_RASTER_NATIVE
	if (!(a & 3) && !(b & 3) && !(ss & 3) && !(ds & 3) &&
	    ss/4 <= INT_MAX && ds/4 <= INT_MAX) {
		pthread_once(&qd_pixman_once,qd_bind_pixman);
		if (qd_pixman_blt && qd_pixman_blt((uint32_t*)src,(uint32_t*)dst,(int)(ss/4),(int)(ds/4),
			bytes*8,bytes*8,sx,sy,dx,dy,w,h)) return 1;
	}
#endif
	for (int row=0;row<h;++row)
		memcpy((uint8_t*)dst+((size_t)dy+row)*ds+(size_t)dx*bytes,
		       (const uint8_t*)src+((size_t)sy+row)*ss+(size_t)sx*bytes,(size_t)w*bytes);
	return 1;
}
#endif
