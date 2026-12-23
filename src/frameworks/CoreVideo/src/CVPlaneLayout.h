/* SPDX-License-Identifier: GPL-3.0-or-later
 * Checked generic image plane layout. CoreVideo supplies format metadata and
 * retains IOSurface ownership, alignment and guest ABI requirements.
 */
#ifndef DARLING_CV_PLANE_LAYOUT_H
#define DARLING_CV_PLANE_LAYOUT_H
#include <stddef.h>
#include <stdint.h>
struct __CVPlane {
	size_t width, height, bytesPerRow, offset;
};
static inline int darling_cv_align(size_t value,size_t alignment,size_t *out) {
	if (!alignment) return 0;
	size_t rem=value%alignment, extra=rem ? alignment-rem : 0;
	if (extra>SIZE_MAX-value) return 0;
	*out=value+extra;return 1;
}
// Check an externally provided packed stride using the same arithmetic
// as a newly allocated plane. No ownership or allocation is performed here.
static inline int darling_cv_packed_size(size_t width,size_t height,
		size_t bytes,size_t stride,size_t *total) {
	if (!width || !height || !bytes || !stride || width > stride/bytes ||
	    height > SIZE_MAX/stride) return 0;
	*total=height*stride;
	return 1;
}
static inline int darling_cv_layout(size_t width,size_t height,size_t rowAlignment,
		size_t count,const size_t *bytes,const size_t *hsub,const size_t *vsub,
		struct __CVPlane *planes,size_t *total) {
	if (!width || !height || !rowAlignment || !count) return 0;
	size_t end=0;
	for (size_t i=0;i<count;++i) {
		if (!bytes[i] || !hsub[i] || !vsub[i]) return 0;
		// Quotient + nonzero remainder avoids overflow in ceil division.
		size_t w=width/hsub[i]+(width%hsub[i]!=0);
		size_t h=height/vsub[i]+(height%vsub[i]!=0);
		if (w>SIZE_MAX/bytes[i]) return 0;
		size_t row,offset,length;
		if (!darling_cv_align(w*bytes[i],rowAlignment,&row) ||
		    !darling_cv_align(end,64,&offset) ||
		    !darling_cv_packed_size(w,h,bytes[i],row,&length) || length>SIZE_MAX-offset)
			return 0;
		planes[i]=(struct __CVPlane){w,h,row,offset};
		end=offset+length;
	}
	*total=end;
	return 1;
}
#endif
