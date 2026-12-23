/* SPDX-License-Identifier: GPL-3.0-or-later
 * Copyright (C) 2026 Lubos Dolezel
 * The region set-operation engine extracted from Darling's QDRegions.c.
 * Portable test builds can use the public Cairo host ABI by setting
 * QD_REGION_CAIRO_PATH at compile time. The guest path is fixed by default.
 */
#ifndef DARLING_QD_REGION_MATH_H
#define DARLING_QD_REGION_MATH_H
#include <stdint.h>
#include <stdlib.h>
#include <pthread.h>

typedef struct {
	int32_t top, left, bottom, right;
} IRect;

typedef enum {
	OpUnion,
	OpSect,
	OpDiff,
	OpXor
} RegionOp;

typedef struct {
	int32_t *x; // pairs: start, end
	int32_t n;  // number of spans
} Spans;

static int compareInt(const void *a, const void *b) {
	int32_t x = *(const int32_t *) a, y = *(const int32_t *) b;
	return x < y ? -1 : (x > y);
}

static int compareSpan(const void *a, const void *b) {
	const int32_t *x = a, *y = b;
	int order = compareInt(x,y);
	return order ? order : compareInt(x+1,y+1);
}

// The merged horizontal spans of the rectangles covering the band [y0, y1).
static void spansForBand(const IRect *rects, int32_t count, int32_t y0, int32_t y1, Spans *out) {
	int32_t *pairs = malloc((size_t) (count > 0 ? count : 1) * 2 * sizeof(int32_t));
	int32_t n = 0;
	out->x = pairs;
	out->n = 0;
	if (pairs == NULL)
		return;
	for (int32_t i = 0; i < count; i++) {
		if (rects[i].top <= y0 && rects[i].bottom >= y1 && rects[i].right > rects[i].left) {
			pairs[2*n] = rects[i].left;
			pairs[2*n+1] = rects[i].right;
			++n;
		}
	}
	qsort(pairs,(size_t)n,2*sizeof(*pairs),compareSpan);
	int32_t merged = 0;
	for (int32_t i = 0; i < n; i++) {
		if (merged > 0 && pairs[2 * i] <= pairs[2 * (merged - 1) + 1]) {
			if (pairs[2 * i + 1] > pairs[2 * (merged - 1) + 1])
				pairs[2 * (merged - 1) + 1] = pairs[2 * i + 1];
		} else {
			pairs[2 * merged] = pairs[2 * i];
			pairs[2 * merged + 1] = pairs[2 * i + 1];
			merged++;
		}
	}
	out->n = merged;
}

static int inSpans(const Spans *s, int32_t x) {
	for (int32_t i = 0; i < s->n; i++) {
		if (x >= s->x[2 * i] && x < s->x[2 * i + 1])
			return 1;
	}
	return 0;
}

static int wanted(RegionOp op, int inA, int inB) {
	switch (op) {
	case OpUnion: return inA || inB;
	case OpSect: return inA && inB;
	case OpDiff: return inA && !inB;
	case OpXor: return inA != inB;
	}
	return 0;
}

static int sameSpans(const IRect *band, int32_t bandCount, const int32_t *x, int32_t n) {
	if (bandCount != n)
		return 0;
	for (int32_t i = 0; i < n; i++) {
		if (band[i].left != x[2 * i] || band[i].right != x[2 * i + 1])
			return 0;
	}
	return 1;
}

// The result of op on two canonical rectangle lists: a canonical list in
// *out (malloc'ed, possibly NULL when empty) of *outCount rectangles. False
// when memory ran out.
// Cairo is already provided by Darling's GUI ELF wrapper. Use its public
// region API on little-endian guests; the classic handle format stays here.
// The PowerPC bridge cannot pass host-endian cairo_rectangle_int_t records.
#if !defined(QD_REGION_FORCE_PORTABLE) && !defined(__BIG_ENDIAN__) && (!defined(__BYTE_ORDER__) || __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__)
#include <dlfcn.h>
#include <limits.h>
#ifndef QD_REGION_CAIRO_PATH
#define QD_REGION_CAIRO_PATH "/usr/lib/native/libcairo.dylib"
#endif

typedef struct QDCairoRegion QDCairoRegion;
typedef struct { int x, y, width, height; } QDCairoRect;
static struct {
	QDCairoRegion *(*create)(const QDCairoRect *, int);
	void (*destroy)(QDCairoRegion *);
	int (*status)(const QDCairoRegion *);
	int (*unite)(QDCairoRegion *, const QDCairoRegion *);
	int (*intersect)(QDCairoRegion *, const QDCairoRegion *);
	int (*subtract)(QDCairoRegion *, const QDCairoRegion *);
	int (*xor_region)(QDCairoRegion *, const QDCairoRegion *);
	int (*count)(const QDCairoRegion *);
	void (*rectangle)(const QDCairoRegion *, int, QDCairoRect *);
	int available;
} cairoRegion;
static pthread_once_t cairoRegionOnce = PTHREAD_ONCE_INIT;

static void bindCairoRegion(void) {
	void *lib = dlopen(QD_REGION_CAIRO_PATH, RTLD_LOCAL | RTLD_NOW);
	if (!lib)
		return;
#define BIND(field, symbol) do { \
	*(void **) &cairoRegion.field = dlsym(lib, "cairo_region_" symbol); \
	if (!cairoRegion.field) { dlclose(lib); return; } \
} while (0)
	BIND(create, "create_rectangles");
	BIND(destroy, "destroy");
	BIND(status, "status");
	BIND(unite, "union");
	BIND(intersect, "intersect");
	BIND(subtract, "subtract");
	BIND(xor_region, "xor");
	BIND(count, "num_rectangles");
	BIND(rectangle, "get_rectangle");
#undef BIND
	cairoRegion.available = 1;
}

// Convert explicitly instead of casting between classic and Cairo layouts.
static QDCairoRegion *makeCairoRegion(const IRect *r, int32_t n) {
	if (n < 0 || (size_t)n > SIZE_MAX / sizeof(QDCairoRect))
		return NULL;
	QDCairoRect *rects = n ? malloc((size_t)n * sizeof(*rects)) : NULL;
	if (n && !rects)
		return NULL;
	int count = 0;
	for (int32_t i = 0; i < n; ++i) {
		int64_t w = (int64_t)r[i].right - r[i].left;
		int64_t h = (int64_t)r[i].bottom - r[i].top;
		if (w <= 0 || h <= 0)
			continue;
		if (w > INT_MAX || h > INT_MAX) {
			free(rects);
			return NULL;
		}
		rects[count++] = (QDCairoRect){r[i].left, r[i].top, (int)w, (int)h};
	}
	QDCairoRegion *region = cairoRegion.create(rects, count);
	free(rects);
	return region;
}

// -1 means the native backend is unavailable; 0 means the operation failed.
static int combineCairo(const IRect *a, int32_t na, const IRect *b, int32_t nb,
		RegionOp op, IRect **out, int32_t *outCount) {
	pthread_once(&cairoRegionOnce, bindCairoRegion);
	if (!cairoRegion.available)
		return -1;
	*out = NULL;
	*outCount = 0;
	QDCairoRegion *ra = makeCairoRegion(a, na), *rb = makeCairoRegion(b, nb);
	int ok = 0;
	if (!ra || !rb || cairoRegion.status(ra) || cairoRegion.status(rb))
		goto done;
	int status;
	switch (op) {
	case OpUnion: status = cairoRegion.unite(ra, rb); break;
	case OpSect: status = cairoRegion.intersect(ra, rb); break;
	case OpDiff: status = cairoRegion.subtract(ra, rb); break;
	case OpXor: status = cairoRegion.xor_region(ra, rb); break;
	default: goto done;
	}
	if (status)
		goto done;
	int count = cairoRegion.count(ra);
	if (count < 0 || (size_t)count > SIZE_MAX / sizeof(IRect))
		goto done;
	IRect *result = count ? malloc((size_t)count * sizeof(*result)) : NULL;
	if (count && !result)
		goto done;
	for (int i = 0; i < count; ++i) {
		QDCairoRect r;
		cairoRegion.rectangle(ra, i, &r);
		int64_t right = (int64_t)r.x + r.width, bottom = (int64_t)r.y + r.height;
		if (right > INT32_MAX || bottom > INT32_MAX) {
			free(result);
			goto done;
		}
		result[i] = (IRect){r.y, r.x, (int32_t)bottom, (int32_t)right};
	}
	*out = result;
	*outCount = count;
	ok = 1;
done:
	if (ra) cairoRegion.destroy(ra);
	if (rb) cairoRegion.destroy(rb);
	return ok;
}
#endif

static int combinePortable(const IRect *a, int32_t na, const IRect *b, int32_t nb, RegionOp op, IRect **out, int32_t *outCount) {
	// Validate counts before computing temporary array lengths.
	*out = NULL;
	*outCount = 0;
	if (na < 0 || nb < 0 || (na && !a) || (nb && !b) ||
	    (int64_t)na + nb > (INT32_MAX - 1) / 2 ||
	    (size_t)((int64_t)na + nb) > SIZE_MAX / sizeof(int32_t) / 2 - 1 ||
	    op < OpUnion || op > OpXor)
		return 0;
	int32_t ny = 0;
	int32_t *ys = malloc((size_t) (2 * (na + nb) + 1) * sizeof(int32_t));
	IRect *result = NULL;
	int32_t count = 0, capacity = 0;
	*out = NULL;
	*outCount = 0;
	if (ys == NULL)
		return 0;
	for (int32_t i = 0; i < na; i++) {
		ys[ny++] = a[i].top;
		ys[ny++] = a[i].bottom;
	}
	for (int32_t i = 0; i < nb; i++) {
		ys[ny++] = b[i].top;
		ys[ny++] = b[i].bottom;
	}
	qsort(ys, (size_t) ny, sizeof(int32_t), compareInt);

	int32_t prevStart = 0, prevCount = 0, prevBottom = 0;
	int ok = 1;
	for (int32_t k = 0; ok && k + 1 < ny; k++) {
		int32_t y0 = ys[k], y1 = ys[k + 1];
		if (y1 <= y0)
			continue;
		Spans sa, sb;
		spansForBand(a, na, y0, y1, &sa);
		spansForBand(b, nb, y0, y1, &sb);
		int32_t np = 2 * (sa.n + sb.n) + 1;
		int32_t *pts = malloc((size_t) np * sizeof(int32_t));
		int32_t *spans = malloc((size_t) (sa.n + sb.n + 1) * 2 * sizeof(int32_t));
		if (sa.x == NULL || sb.x == NULL || pts == NULL || spans == NULL) {
			ok = 0;
		} else {
			int32_t npts = 0, nspans = 0;
			for (int32_t i = 0; i < 2 * sa.n; i++) pts[npts++] = sa.x[i];
			for (int32_t i = 0; i < 2 * sb.n; i++) pts[npts++] = sb.x[i];
			qsort(pts, (size_t) npts, sizeof(int32_t), compareInt);
			// Each segment between neighbouring end points is wholly in or
			// out of each input; consecutive wanted segments make one span.
			for (int32_t i = 0; i + 1 < npts; i++) {
				if (pts[i + 1] == pts[i])
					continue;
				if (!wanted(op, inSpans(&sa, pts[i]), inSpans(&sb, pts[i])))
					continue;
				if (nspans > 0 && spans[2 * (nspans - 1) + 1] == pts[i]) {
					spans[2 * (nspans - 1) + 1] = pts[i + 1];
				} else {
					spans[2 * nspans] = pts[i];
					spans[2 * nspans + 1] = pts[i + 1];
					nspans++;
				}
			}

			if (nspans == 0) {
				prevCount = 0;
			} else {
				// A touching band with the same spans extends the previous one.
				IRect *prev = prevCount > 0 ? &result[prevStart] : NULL;
				if (prev != NULL && prevBottom == y0 && sameSpans(prev, prevCount, spans, nspans)) {
					for (int32_t i = 0; i < prevCount; i++)
						prev[i].bottom = y1;
					prevBottom = y1;
				} else {
					if (nspans > INT32_MAX-count || (size_t)count+nspans > SIZE_MAX/sizeof(IRect)) {
						ok=0;
					} else if (count+nspans > capacity) {
						int32_t need=count+nspans;
						int32_t newCapacity = capacity ? capacity : 16;
						while (newCapacity < need) {
							if (newCapacity > INT32_MAX/2 || (size_t)newCapacity > SIZE_MAX/sizeof(IRect)/2) {
								newCapacity=need;
								break;
							}
							newCapacity*=2;
						}
						IRect *grown = realloc(result, (size_t) newCapacity * sizeof(IRect));
						if (grown == NULL) {
							ok = 0;
						} else {
							result = grown;
							capacity = newCapacity;
						}
					}
					if (ok) {
						prevStart = count;
						prevCount = nspans;
						prevBottom = y1;
						for (int32_t i = 0; i < nspans; i++) {
							result[count].top = y0;
							result[count].bottom = y1;
							result[count].left = spans[2 * i];
							result[count].right = spans[2 * i + 1];
							count++;
						}
					}
				}
			}
		}
		free(sa.x);
		free(sb.x);
		free(pts);
		free(spans);
	}
	free(ys);
	if (!ok) {
		free(result);
		return 0;
	}
	*out = result;
	*outCount = count;
	return 1;
}

// Backend selection stays separate from handle management: portable geometry
// remains available on unsupported guest architectures and missing wrappers.
static int combine(const IRect *a, int32_t na, const IRect *b, int32_t nb, RegionOp op, IRect **out, int32_t *outCount) {

	*out = NULL;
	*outCount = 0;
	if (na < 0 || nb < 0 || (na && !a) || (nb && !b) || op < OpUnion || op > OpXor)
		return 0;
#if !defined(QD_REGION_FORCE_PORTABLE) && !defined(__BIG_ENDIAN__) && (!defined(__BYTE_ORDER__) || __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__)
	// The Cairo API uses signed int widths and heights, including extents.
	// Fall back when the union's bounding box cannot be represented.
	int64_t left = INT32_MAX, top = INT32_MAX, right = INT32_MIN, bottom = INT32_MIN;
	for (int group = 0; group < 2; ++group) {
		const IRect *rects = group ? b : a;
		int32_t count = group ? nb : na;
		for (int32_t k = 0; k < count; ++k) {
			const IRect *r = rects + k;
			if (r->right <= r->left || r->bottom <= r->top) continue;
			if (left > r->left) left = r->left;
			if (top > r->top) top = r->top;
			if (right < r->right) right = r->right;
			if (bottom < r->bottom) bottom = r->bottom;
		}
	}
	if (right - left <= INT_MAX && bottom - top <= INT_MAX) {
		int nativeResult = combineCairo(a, na, b, nb, op, out, outCount);
		if (nativeResult >= 0)
			return nativeResult;
	}
#endif
	return combinePortable(a, na, b, nb, op, out, outCount);
}

#endif
