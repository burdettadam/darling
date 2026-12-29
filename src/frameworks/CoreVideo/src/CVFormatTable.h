/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef DARLING_CV_FORMAT_TABLE_H
#define DARLING_CV_FORMAT_TABLE_H
/* One source of truth for built-in descriptions and creatable buffer layouts.
 * Format metadata can exist even when CVPixelBuffer cannot allocate it.
 * Packed fields: type, allocatable, bytes/pixel, bits/block, bits/component,
 * block width, RGB, alpha, grayscale, YCbCr, component range.
 */
#define DARLING_CV_PACKED_FORMATS(X) \
 X(kCVPixelFormatType_8Indexed,1,1,8,8,1,false,false,false,false,NULL) \
 X(kCVPixelFormatType_ARGB2101010LEPacked,1,4,32,10,1,true,true,false,false,NULL) \
 X(kCVPixelFormatType_32ARGB,1,4,32,8,1,true,true,false,false,NULL) \
 X(kCVPixelFormatType_32BGRA,1,4,32,8,1,true,true,false,false,NULL) \
 X(kCVPixelFormatType_32ABGR,1,4,32,8,1,true,true,false,false,NULL) \
 X(kCVPixelFormatType_32RGBA,1,4,32,8,1,true,true,false,false,NULL) \
 X(kCVPixelFormatType_24RGB,1,3,24,8,1,true,false,false,false,NULL) \
 X(kCVPixelFormatType_24BGR,1,3,24,8,1,true,false,false,false,NULL) \
 X(kCVPixelFormatType_64RGBAHalf,1,8,64,16,1,true,true,false,false,NULL) \
 X(kCVPixelFormatType_128RGBAFloat,0,16,128,32,1,true,true,false,false,NULL) \
 X(kCVPixelFormatType_OneComponent8,1,1,8,8,1,false,false,true,false,NULL) \
 X(kCVPixelFormatType_OneComponent16Half,0,2,16,16,1,false,false,true,false,NULL) \
 X(kCVPixelFormatType_OneComponent32Float,0,4,32,32,1,false,false,true,false,NULL) \
 X(kCVPixelFormatType_TwoComponent8,0,2,16,8,1,false,false,false,false,NULL) \
 X(kCVPixelFormatType_422YpCbCr8,1,2,32,8,2,false,false,false,true,&kCVPixelFormatComponentRange_VideoRange) \
 X(kCVPixelFormatType_422YpCbCr8_yuvs,1,2,32,8,2,false,false,false,true,&kCVPixelFormatComponentRange_VideoRange)

/* Planar fields: type, plane count, component range, byte and subsampling
 * triples. Keep the tuples literal so both consumers use identical values. */
#define DARLING_CV_PLANAR_FORMATS(X) \
 X(kCVPixelFormatType_420YpCbCr8Planar,3,kCVPixelFormatComponentRange_VideoRange,1,1,1,1,2,2,1,2,2) \
 X(kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,2,kCVPixelFormatComponentRange_VideoRange,1,2,0,1,2,0,1,2,0) \
 X(kCVPixelFormatType_420YpCbCr8BiPlanarFullRange,2,kCVPixelFormatComponentRange_FullRange,1,2,0,1,2,0,1,2,0) \
 X(kCVPixelFormatType_422YpCbCr8BiPlanarVideoRange,2,kCVPixelFormatComponentRange_VideoRange,1,2,0,1,2,0,1,1,0) \
 X(kCVPixelFormatType_422YpCbCr8BiPlanarFullRange,2,kCVPixelFormatComponentRange_FullRange,1,2,0,1,2,0,1,1,0)
#endif
