/*
 This file is part of Darling.

 Copyright (C) 2026 Darling Developers

 Darling is free software: you can redistribute it and/or modify
 it under the terms of the GNU General Public License as published by
 the Free Software Foundation, either version 3 of the License, or
 (at your option) any later version.

 Darling is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 GNU General Public License for more details.

 You should have received a copy of the GNU General Public License
 along with Darling.  If not, see <http://www.gnu.org/licenses/>.
*/

#include <CoreVideo/CoreVideo.h>
#include <CoreVideo/CVPixelFormatDescription.h>
#include <CoreFoundation/CoreFoundation.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include "CVFormatTable.h"

static pthread_mutex_t gRegistryMutex = PTHREAD_MUTEX_INITIALIZER;
static CFMutableDictionaryRef gPixelFormatRegistry = NULL;

struct PackedFormatSpec {
	OSType pixelFormat;
	int32_t bitsPerBlock;
	int32_t bitsPerComponent;
	int32_t blockWidth;
	Boolean containsRGB;
	Boolean containsAlpha;
	Boolean containsGrayscale;
	Boolean containsYCbCr;
	const CFStringRef *componentRange;
};

struct PlaneSpec {
	int32_t bitsPerBlock;
	int32_t bitsPerComponent;
	int32_t hSubsampling;
	int32_t vSubsampling;
};

static void setInt32(CFMutableDictionaryRef dict, CFStringRef key, int32_t value)
{
	CFNumberRef num = CFNumberCreate(kCFAllocatorDefault, kCFNumberSInt32Type, &value);
	if (num != NULL) {
		CFDictionarySetValue(dict, key, num);
		CFRelease(num);
	}
}

static CFMutableDictionaryRef createBaseDescription(OSType pixelFormat, Boolean containsRGB,
	Boolean containsAlpha, Boolean containsGrayscale, Boolean containsYCbCr, CFStringRef componentRange)
{
	CFMutableDictionaryRef desc = CFDictionaryCreateMutable(kCFAllocatorDefault, 0,
		&kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
	if (desc == NULL)
		return NULL;

	setInt32(desc, kCVPixelFormatConstant, (int32_t)pixelFormat);
	CFDictionarySetValue(desc, kCVPixelFormatContainsRGB, containsRGB ? kCFBooleanTrue : kCFBooleanFalse);
	CFDictionarySetValue(desc, kCVPixelFormatContainsAlpha, containsAlpha ? kCFBooleanTrue : kCFBooleanFalse);
	CFDictionarySetValue(desc, kCVPixelFormatContainsGrayscale, containsGrayscale ? kCFBooleanTrue : kCFBooleanFalse);
	CFDictionarySetValue(desc, kCVPixelFormatContainsYCbCr, containsYCbCr ? kCFBooleanTrue : kCFBooleanFalse);
	if (componentRange != NULL)
		CFDictionarySetValue(desc, kCVPixelFormatComponentRange, componentRange);

	return desc;
}

static void registerDescriptionLocked(OSType pixelFormat, CFDictionaryRef desc)
{
	SInt32 keyVal = (SInt32)pixelFormat;
	CFNumberRef key = CFNumberCreate(kCFAllocatorDefault, kCFNumberSInt32Type, &keyVal);
	if (key == NULL)
		return;

	CFDictionaryRef copy = CFDictionaryCreateCopy(kCFAllocatorDefault, desc);
	if (copy != NULL) {
		CFDictionarySetValue(gPixelFormatRegistry, key, copy);
		CFRelease(copy);
	}
	CFRelease(key);
}

static void addPackedFormatLocked(const struct PackedFormatSpec *spec)
{
	CFStringRef range = spec->componentRange ? *spec->componentRange : NULL;
	CFMutableDictionaryRef desc = createBaseDescription(spec->pixelFormat, spec->containsRGB,
		spec->containsAlpha, spec->containsGrayscale, spec->containsYCbCr, range);
	if (desc == NULL)
		return;

	setInt32(desc, kCVPixelFormatBitsPerBlock, spec->bitsPerBlock);
	setInt32(desc, kCVPixelFormatBitsPerComponent, spec->bitsPerComponent);
	setInt32(desc, kCVPixelFormatBlockWidth, spec->blockWidth);
	setInt32(desc, kCVPixelFormatBlockHeight, 1);

	registerDescriptionLocked(spec->pixelFormat, desc);
	CFRelease(desc);
}

static void addPlanarFormatLocked(OSType pixelFormat, size_t planeCount,
	const struct PlaneSpec *planes, CFStringRef componentRange)
{
	CFMutableDictionaryRef desc = createBaseDescription(pixelFormat, false, false, false, true, componentRange);
	if (desc == NULL)
		return;

	CFMutableArrayRef planeArray = CFArrayCreateMutable(kCFAllocatorDefault, (CFIndex)planeCount, &kCFTypeArrayCallBacks);
	if (planeArray != NULL) {
		for (size_t i = 0; i < planeCount; i++) {
			CFMutableDictionaryRef plane = CFDictionaryCreateMutable(kCFAllocatorDefault, 0,
				&kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
			if (plane == NULL)
				continue;

			setInt32(plane, kCVPixelFormatBitsPerBlock, planes[i].bitsPerBlock);
			setInt32(plane, kCVPixelFormatBitsPerComponent, planes[i].bitsPerComponent);
			setInt32(plane, kCVPixelFormatBlockWidth, 1);
			setInt32(plane, kCVPixelFormatBlockHeight, 1);
			setInt32(plane, kCVPixelFormatHorizontalSubsampling, planes[i].hSubsampling);
			setInt32(plane, kCVPixelFormatVerticalSubsampling, planes[i].vSubsampling);

			CFDictionaryRef immutablePlane = CFDictionaryCreateCopy(kCFAllocatorDefault, plane);
			CFRelease(plane);
			if (immutablePlane != NULL) {
				CFArrayAppendValue(planeArray, immutablePlane);
				CFRelease(immutablePlane);
			}
		}

		CFArrayRef immutablePlanes = CFArrayCreateCopy(kCFAllocatorDefault, planeArray);
		CFRelease(planeArray);
		if (immutablePlanes != NULL) {
			CFDictionarySetValue(desc, kCVPixelFormatPlanes, immutablePlanes);
			CFRelease(immutablePlanes);
		}
	}

	registerDescriptionLocked(pixelFormat, desc);
	CFRelease(desc);
}

static void ensureRegistryInitializedLocked(void)
{
	if (gPixelFormatRegistry != NULL)
		return;

	gPixelFormatRegistry = CFDictionaryCreateMutable(kCFAllocatorDefault, 0,
		&kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
	if (gPixelFormatRegistry == NULL)
		return;

#define CV_PACKED(type, alloc, bytes, bits, component, width, rgb, alpha, gray, yuv, range) \
	{ type, bits, component, width, rgb, alpha, gray, yuv, range },
	static const struct PackedFormatSpec packedSpecs[] = {
		DARLING_CV_PACKED_FORMATS(CV_PACKED)
	};
#undef CV_PACKED
	for (size_t i = 0; i < sizeof(packedSpecs) / sizeof(packedSpecs[0]); i++)
		addPackedFormatLocked(&packedSpecs[i]);

#define CV_PLANAR(type, count, range, b0,b1,b2, h0,h1,h2, v0,v1,v2) do { \
	const struct PlaneSpec planes[] = { \
		{ (b0)*8, 8, h0, v0 }, { (b1)*8, 8, h1, v1 }, { (b2)*8, 8, h2, v2 } \
	}; \
	addPlanarFormatLocked(type, count, planes, range); \
} while (0);
	DARLING_CV_PLANAR_FORMATS(CV_PLANAR)
#undef CV_PLANAR
}

CFDictionaryRef CVPixelFormatDescriptionCreateWithPixelFormatType(CFAllocatorRef allocator, OSType pixelFormat)
{
	SInt32 keyVal = (SInt32)pixelFormat;
	CFNumberRef key = CFNumberCreate(kCFAllocatorDefault, kCFNumberSInt32Type, &keyVal);
	if (key == NULL)
		return NULL;

	pthread_mutex_lock(&gRegistryMutex);
	ensureRegistryInitializedLocked();
	CFDictionaryRef stored = gPixelFormatRegistry
		? (CFDictionaryRef)CFDictionaryGetValue(gPixelFormatRegistry, key)
		: NULL;
	if (stored != NULL)
		CFRetain(stored);
	pthread_mutex_unlock(&gRegistryMutex);

	CFRelease(key);
	if (stored == NULL)
		return NULL;

	CFDictionaryRef result = CFDictionaryCreateCopy(allocator, stored);
	CFRelease(stored);
	return result;
}

CFArrayRef CVPixelFormatDescriptionArrayCreateWithAllPixelFormatTypes(CFAllocatorRef allocator)
{
	pthread_mutex_lock(&gRegistryMutex);
	ensureRegistryInitializedLocked();
	CFIndex count = gPixelFormatRegistry ? CFDictionaryGetCount(gPixelFormatRegistry) : 0;
	const void **keys = NULL;
	if (count > 0) {
		keys = (const void **)malloc(sizeof(const void *) * (size_t)count);
		if (keys == NULL) {
			pthread_mutex_unlock(&gRegistryMutex);
			return NULL;
		}
		CFDictionaryGetKeysAndValues(gPixelFormatRegistry, keys, NULL);
	}
	CFArrayRef array = CFArrayCreate(allocator, keys, count, &kCFTypeArrayCallBacks);
	pthread_mutex_unlock(&gRegistryMutex);

	free(keys);
	return array;
}

void CVPixelFormatDescriptionRegisterDescriptionWithPixelFormatType(CFDictionaryRef description, OSType pixelFormat)
{
	if (description == NULL)
		return;

	CFDictionaryRef copy = CFDictionaryCreateCopy(kCFAllocatorDefault, description);
	if (copy == NULL)
		return;

	SInt32 keyVal = (SInt32)pixelFormat;
	CFNumberRef key = CFNumberCreate(kCFAllocatorDefault, kCFNumberSInt32Type, &keyVal);
	if (key == NULL) {
		CFRelease(copy);
		return;
	}

	CFDictionaryRef previous = NULL;
	pthread_mutex_lock(&gRegistryMutex);
	ensureRegistryInitializedLocked();
	if (gPixelFormatRegistry != NULL) {
		previous = (CFDictionaryRef)CFDictionaryGetValue(gPixelFormatRegistry, key);
		if (previous != NULL)
			CFRetain(previous);
		CFDictionarySetValue(gPixelFormatRegistry, key, copy);
	}
	pthread_mutex_unlock(&gRegistryMutex);

	if (previous != NULL)
		CFRelease(previous);
	CFRelease(key);
	CFRelease(copy);
}
