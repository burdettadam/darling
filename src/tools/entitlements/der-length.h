/* SPDX-License-Identifier: GPL-3.0-only
 * Generic ASN.1 definite-length codec. No entitlement-specific schema or
 * signature validation policy is present here.
 */
#ifndef DARLING_DER_LENGTH_H
#define DARLING_DER_LENGTH_H
#include <stddef.h>
#include <stdint.h>
#include <limits.h>
#include <stdbool.h>
// Only generic ASN.1 length encoding is delegated. Entitlement tags,
// ordering, and policy stay in Darling's existing implementation.
#if defined(__APPLE__) && defined(__LP64__) && !defined(DARLING_ENTITLEMENTS_TASN1_PATH) && !defined(DARLING_ENTITLEMENTS_DISABLE_TASN1)
#define DARLING_ENTITLEMENTS_TASN1_PATH "/usr/lib/native/libentitlements_tasn1.dylib"
#endif
#ifdef DARLING_ENTITLEMENTS_TASN1_PATH
#include <dlfcn.h>
#include <pthread.h>
static pthread_once_t derLibraryOnce = PTHREAD_ONCE_INIT;
static void (*derLengthEncode)(unsigned long, unsigned char*, int*);
static long (*derLengthDecode)(const unsigned char*, int, int*);
static void bindDerLibrary(void) {
	void* lib = dlopen(DARLING_ENTITLEMENTS_TASN1_PATH, RTLD_LOCAL | RTLD_NOW);
	if (!lib) return;
#ifdef __APPLE__
	int (*available)(void) = (int (*)(void))dlsym(lib, "darling_entitlements_tasn1_available");
	if (!available || !available()) { dlclose(lib); return; }
#endif
	*(void**)&derLengthEncode = dlsym(lib, "asn1_length_der");
	*(void**)&derLengthDecode = dlsym(lib, "asn1_get_length_der");
	if (!derLengthEncode || !derLengthDecode) {
		derLengthEncode = NULL; derLengthDecode = NULL; dlclose(lib);
	}
}
#endif


static inline size_t darling_der_encode_length(size_t length, uint8_t out[1+sizeof(size_t)]) {
#ifdef DARLING_ENTITLEMENTS_TASN1_PATH
	pthread_once(&derLibraryOnce, bindDerLibrary);
	if (derLengthEncode && length <= INT_MAX) {
		int encoded = 0;
		derLengthEncode((unsigned long)length,out,&encoded);
		return encoded > 0 && (size_t)encoded <= 1+sizeof(size_t) ? (size_t)encoded : 0;
	}
#endif
	if (length < 0x80) { out[0]=(uint8_t)length; return 1; }
	uint8_t digits[sizeof(size_t)]; size_t count=0;
	for (size_t rest=length;rest;rest>>=8) digits[count++]=(uint8_t)rest;
	out[0]=(uint8_t)(0x80|count);
	for (size_t i=0;i<count;i++) out[i+1]=digits[count-1-i];
	return count+1;
}

// 'available' includes both length and payload. Reject indefinite and
// oversized lengths before entering either backend. Legacy decoding policy
// (including non-minimal but definite lengths) is intentionally retained.
static inline bool darling_der_decode_length(const uint8_t *bytes,size_t available,
		size_t *length,size_t *consumed) {
	if (!available) return false;
	size_t n=bytes[0]&0x7f;
	bool extended=(bytes[0]&0x80)!=0;
	if (extended && (!n || n>sizeof(size_t) || n>available-1)) return false;
	size_t prefix=extended ? n+1 : 1;
#ifdef DARLING_ENTITLEMENTS_TASN1_PATH
	pthread_once(&derLibraryOnce, bindDerLibrary);
	if (derLengthDecode && available <= INT_MAX) {
		int used=0;
		long decoded=derLengthDecode(bytes,(int)available,&used);
		if (decoded<0 || used<=0 || (size_t)used!=prefix || (size_t)decoded>available-prefix)
			return false;
		*length=(size_t)decoded;*consumed=prefix;return true;
	}
#endif
	size_t value=extended ? 0 : bytes[0];
	if (extended) for (size_t i=1;i<prefix;i++) value=(value<<8)|bytes[i];
	if (value>available-prefix) return false;
	*length=value;*consumed=prefix;return true;
}
#endif
