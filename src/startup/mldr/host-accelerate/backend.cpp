// SPDX-License-Identifier: GPL-3.0-or-later
#include "backend.h"
#include <cmath>
#include <dlfcn.h>
#include <cstring>
#include <limits>
#include <vector>
#include <cstdlib>
#include <string>

namespace {
template<typename T> T symbol(void *lib, const char *name) {
    return lib ? reinterpret_cast<T>(dlsym(lib, name)) : nullptr;
}
void *openblas() {
    // Pin to the LP64 OpenBLAS SONAME; refuse ILP64 even if installed under it.
    static void *lib = []() -> void * {
        void *h = dlopen("libopenblas.so.0", RTLD_NOW | RTLD_LOCAL);
        auto config = symbol<const char *(*)()>(h, "openblas_get_config");
        if (!config || !config() || std::strstr(config(), "USE64BITINT")) {
            if (h) dlclose(h);
            return nullptr;
        }
        return h;
    }();
    return lib;
}
// Debian/Ubuntu also ship split liblapack and libopenblas binaries in the
// same OpenBLAS flavor directory. Their identical implementations have
// different ELF symbol addresses. Require canonical object paths in that
// exact flavor directory, not merely a generic liblapack SONAME.
std::string object_path(void *address) {
    Dl_info info{};
    if (!address || !dladdr(address, &info) || !info.dli_fname) return {};
    char *path = realpath(info.dli_fname, nullptr);
    std::string result = path ? path : "";
    free(path);
    return result;
}
bool same_openblas_provider(void *expected, void *actual) {
    if (!expected || !actual) return false;
    if (expected == actual) return true;
    auto a = object_path(expected), b = object_path(actual);
    auto ai = a.rfind('/'), bi = b.rfind('/');
    if (ai == std::string::npos || bi == std::string::npos) return false;
    auto dir = a.substr(0, ai);
    auto flavor = dir.substr(dir.rfind('/') + 1);
    return flavor.rfind("openblas-", 0) == 0 && dir == b.substr(0, bi) &&
           a.compare(ai+1, 11, "libopenblas") == 0 &&
           b.compare(bi+1, 12, "liblapack.so") == 0;
}
template<typename T> T lapacke(const char *name, const char *fortran) {
    void *blas = openblas();
    if (auto fn = symbol<T>(blas, name)) return fn;
    if (!blas) return nullptr;
    static void *lib = dlopen("liblapacke.so.3", RTLD_NOW | RTLD_LOCAL);
    void *expected = symbol<void*>(blas, fortran);
    if (!expected) expected = symbol<void*>(blas, "openblas_get_config");
    if (!same_openblas_provider(expected, symbol<void*>(lib, fortran))) return nullptr;
    return symbol<T>(lib, name);
}
void *yuv() {
    static void *lib = dlopen("libyuv.so.0", RTLD_NOW | RTLD_LOCAL);
    return lib;
}
}
// LAPACKE's C ABI avoids compiler-dependent Fortran CHARACTER hidden lengths.
// A separately packaged LAPACKE is accepted only if it resolves to the same OpenBLAS provider.
// *_work returns LAPACKE argument positions (layout is argument one).
constexpr int column_major = 102;
static int fortran_info(int value) { return value < 0 && value > -1000 ? value + 1 : value; }
int da_sposv(char uplo, int n, int nrhs, float *a, int lda, float *b, int ldb, int *info) {
    static auto fn = lapacke<int(*)(int,char,int,int,float*,int,float*,int)>("LAPACKE_sposv_work", "sposv_");
    if (!fn) return 0;
    *info = fortran_info(fn(column_major,uplo,n,nrhs,a,lda,b,ldb));
    return 1;
}
int da_ssyev(char job, char uplo, int n, float *a, int lda, float *w, float *work, int lwork, int *info) {
    static auto fn = lapacke<int(*)(int,char,char,int,float*,int,float*,float*,int)>("LAPACKE_ssyev_work", "ssyev_");
    if (!fn) return 0;
    for (int j = 0; j < n; ++j)
        for (int i = 0; i <= j; ++i)
            if (!std::isfinite(a[uplo == 'U' ? size_t(j)*lda+i : size_t(i)*lda+j])) { *info = 1; return 1; }
    *info = fortran_info(fn(column_major,job,uplo,n,a,lda,w,work,lwork));
    return 1;
}
int da_dsysv(char uplo, int n, int nrhs, double *a, int lda, int *ipiv, double *b, int ldb,
    double *work, int lwork, int *info) {
    static auto fn = lapacke<int(*)(int,char,int,int,double*,int,int*,double*,int,double*,int)>("LAPACKE_dsysv_work", "dsysv_");
    if (!fn) return 0;
    // Netlib DSYSV does not reliably report nonfinite input; retain Darling's positive INFO.
    for (int j = 0; j < n; ++j)
        for (int i = 0; i <= j; ++i)
            if (!std::isfinite(a[uplo == 'U' ? size_t(j)*lda+i : size_t(i)*lda+j])) { *info = 1; return 1; }
    *info = fortran_info(fn(column_major,uplo,n,nrhs,a,lda,ipiv,b,ldb,work,lwork));
    return 1;
}
int da_dgesvd(char ju, char jv, int m, int n, double *a, int lda, double *s, double *u,
    int ldu, double *vt, int ldvt, double *work, int lwork, int *info) {
    static auto fn = lapacke<int(*)(int,char,char,int,int,double*,int,double*,double*,int,double*,int,double*,int)>("LAPACKE_dgesvd_work", "dgesvd_");
    if (!fn) return 0;
    for (int j = 0; j < n; ++j)
        for (int i = 0; i < m; ++i)
            if (!std::isfinite(a[size_t(j)*lda+i])) { *info = 1; return 1; }
    *info = fortran_info(fn(column_major,ju,jv,m,n,a,lda,s,u,ldu,vt,ldvt,work,lwork));
    return 1;
}
#define DA_GEMM(name, type) \
int da_##name(int order, int ta, int tb, int m, int n, int k, type alpha, const type *a, \
    int lda, const type *b, int ldb, type beta, type *c, int ldc) { \
    static auto fn = symbol<void(*)(int,int,int,int,int,int,type,const type*,int,const type*,int,type,type*,int)>(openblas(), "cblas_" #name); \
    if (!fn) return 0; \
    fn(order,ta,tb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc); \
    return 1; \
}
DA_GEMM(sgemm, float)
DA_GEMM(dgemm, double)
#undef DA_GEMM

// Validated BLAS inputs are provided by the guest facade. CBLAS calls are
// resolved by handle to avoid interposing Mach-O names or other providers.
int da_dgemv(int order, int trans, int m, int n, double alpha,
    const double *a, int lda, const double *x, int incx, double beta, double *y, int incy) {
    static auto fn = symbol<void(*)(int,int,int,int,double,const double*,int,const double*,int,double,double*,int)>(openblas(), "cblas_dgemv");
    if (!fn) return 0;
    fn(order,trans,m,n,alpha,a,lda,x,incx,beta,y,incy);
    return 1;
}
int da_dsyrk(int order, int uplo, int trans, int n, int k, double alpha,
    const double *a, int lda, double beta, double *c, int ldc) {
    static auto fn = symbol<void(*)(int,int,int,int,int,double,const double*,int,double,double*,int)>(openblas(), "cblas_dsyrk");
    if (!fn) return 0;
    fn(order,uplo,trans,n,k,alpha,a,lda,beta,c,ldc);
    return 1;
}
// The old untyped level-1 stubs are replaced by these provider calls.
// No independent mathematical kernel is introduced. Separate the status
// and scalar output so a real zero is not mistaken for a missing provider.
#define DA_LEVEL1_VOID(name, params, args, signature) \
int da_##name params { \
    static auto fn = symbol<void(*) signature>(openblas(), "cblas_" #name); \
    if (!fn) return 0; \
    fn args; return 1; \
}
#define DA_LEVEL1_VALUE(name, type, params, args, signature) \
int da_##name params { \
    static auto fn = symbol<type(*) signature>(openblas(), "cblas_" #name); \
    if (!fn || !result) return 0; \
    *result = fn args; return 1; \
}
#define DA_LEVEL1_REAL(p, t) \
DA_LEVEL1_VOID(p##axpy, (int n,t alpha,const t *x,int incx,t *y,int incy), (n,alpha,x,incx,y,incy), (int,t,const t*,int,t*,int)) \
DA_LEVEL1_VOID(p##copy, (int n,const t *x,int incx,t *y,int incy), (n,x,incx,y,incy), (int,const t*,int,t*,int)) \
DA_LEVEL1_VOID(p##swap, (int n,t *x,int incx,t *y,int incy), (n,x,incx,y,incy), (int,t*,int,t*,int)) \
DA_LEVEL1_VOID(p##rot, (int n,t *x,int incx,t *y,int incy,t c,t s), (n,x,incx,y,incy,c,s), (int,t*,int,t*,int,t,t)) \
DA_LEVEL1_VOID(p##rotg, (t *a,t *b,t *c,t *s), (a,b,c,s), (t*,t*,t*,t*)) \
DA_LEVEL1_VOID(p##scal, (int n,t alpha,t *x,int incx), (n,alpha,x,incx), (int,t,t*,int)) \
DA_LEVEL1_VALUE(p##dot, t, (int n,const t *x,int incx,const t *y,int incy,t *result), (n,x,incx,y,incy), (int,const t*,int,const t*,int)) \
DA_LEVEL1_VALUE(p##asum, t, (int n,const t *x,int incx,t *result), (n,x,incx), (int,const t*,int)) \
DA_LEVEL1_VALUE(p##nrm2, t, (int n,const t *x,int incx,t *result), (n,x,incx), (int,const t*,int))
DA_LEVEL1_REAL(s, float)
DA_LEVEL1_REAL(d, double)
// Complex CBLAS vectors use pointer-based pairs, not C++ complex values.
#define DA_LEVEL1_COMPLEX(p, real_scale, t) \
DA_LEVEL1_VOID(p##axpy, (int n,const void *alpha,const void *x,int incx,void *y,int incy), (n,alpha,x,incx,y,incy), (int,const void*,const void*,int,void*,int)) \
DA_LEVEL1_VOID(p##copy, (int n,const void *x,int incx,void *y,int incy), (n,x,incx,y,incy), (int,const void*,int,void*,int)) \
DA_LEVEL1_VOID(p##swap, (int n,void *x,int incx,void *y,int incy), (n,x,incx,y,incy), (int,void*,int,void*,int)) \
DA_LEVEL1_VOID(p##scal, (int n,const void *alpha,void *x,int incx), (n,alpha,x,incx), (int,const void*,void*,int)) \
DA_LEVEL1_VOID(real_scale, (int n,t alpha,void *x,int incx), (n,alpha,x,incx), (int,t,void*,int))
DA_LEVEL1_COMPLEX(c, csscal, float)
DA_LEVEL1_COMPLEX(z, zdscal, double)
#undef DA_LEVEL1_COMPLEX
#define DA_COMPLEX_REAL(name, t) \
DA_LEVEL1_VALUE(name, t, (int n,const void *x,int incx,t *result), (n,x,incx), (int,const void*,int))
DA_COMPLEX_REAL(scasum, float)
DA_COMPLEX_REAL(scnrm2, float)
DA_COMPLEX_REAL(dzasum, double)
DA_COMPLEX_REAL(dznrm2, double)
#undef DA_COMPLEX_REAL
namespace {
auto resolve_dsdot() {
    static auto fn = symbol<double(*)(int,const float*,int,const float*,int)>(openblas(), "cblas_dsdot");
    return fn;
}
}
int da_dsdot(int n,const float *x,int incx,const float *y,int incy,double *result) {
    auto fn = resolve_dsdot();
    if (!fn || !result) return 0;
    *result = fn(n,x,incx,y,incy);
    return 1;
}
DA_LEVEL1_VALUE(sdsdot, float, (int n,float alpha,const float *x,int incx,const float *y,int incy,float *result), (n,alpha,x,incx,y,incy), (int,float,const float*,int,const float*,int))
#undef DA_LEVEL1_REAL
#undef DA_LEVEL1_VALUE
#undef DA_LEVEL1_VOID

// Apple's/Darling's float compatibility tests require double accumulation.
// DS(D)OT is a real OpenBLAS kernel with float inputs and a double result;
// retain layout, stride and alpha/beta adaptation, not a custom dot product.
int da_sgemv_precise(int order, int trans, int m, int n, float alpha,
    const float *a, int lda, const float *x, int incx, float beta, float *y, int incy) {
    if (m <= 0 || n <= 0 || !a || !x || !y || !incx || !incy) return 0;
    auto dot_fn = resolve_dsdot();
    if (!dot_fn) return 0;
    const bool col = order == 102, no_trans = trans == 111;
    const int rows = no_trans ? m : n, cols = no_trans ? n : m;
    const ptrdiff_t row_step = col == no_trans ? 1 : lda;
    const int col_step = col == no_trans ? lda : 1;
    const ptrdiff_t y0 = incy < 0 ? -ptrdiff_t(rows-1)*incy : 0;
    for (int i = 0; i < rows; ++i) {
        auto &out = y[y0 + ptrdiff_t(i)*incy];
        double dot = dot_fn(cols,a+ptrdiff_t(i)*row_step,col_step,x,incx);
        double result = double(alpha)*dot;
        out = beta == 0 ? float(result) : float(result + double(beta)*out);
    }
    return 1;
}
// Widen only once and delegate the O(N*N*K) kernel. This is qualified
// independently of the float OpenBLAS SYRK (which loses cancellation bits).
// Bound temporary memory; the caller retains its legacy path if refused.
int da_ssyrk_precise(int order, int uplo, int trans, int n, int k, float alpha,
    const float *a, int lda, float beta, float *c, int ldc) {
    if (n <= 0 || k <= 0 || !a || !c || !openblas()) return 0;
    constexpr size_t max_elements = (64u*1024u*1024u) / sizeof(double);
    if (size_t(n) > max_elements/size_t(k) || size_t(n) > max_elements/size_t(n)) return 0;
    const size_t na = size_t(n)*k, nc = size_t(n)*n;
    if (na > max_elements-nc) return 0;
    try {
        const bool col = order == 102, nt = trans == 111, upper = uplo == 121;
        auto index = [col](int i,int j,int ld) -> size_t { return col ? size_t(j)*ld+i : size_t(i)*ld+j; };
        std::vector<double> work_a(na), work_c(nc);
        for (int j=0;j<k;++j) for (int i=0;i<n;++i)
            work_a[size_t(j)*n+i] = a[nt ? index(i,j,lda) : index(j,i,lda)];
        if (beta != 0)
            for (int j=0;j<n;++j) for (int i=upper?0:j;i<(upper?j+1:n);++i)
                work_c[size_t(j)*n+i] = c[index(i,j,ldc)];
        if (!da_dsyrk(102,uplo,111,n,k,alpha,work_a.data(),n,beta,work_c.data(),n)) return 0;
        for (int j=0;j<n;++j) for (int i=upper?0:j;i<(upper?j+1:n);++i)
            c[index(i,j,ldc)] = float(work_c[size_t(j)*n+i]);
        return 1;
    } catch (...) { return 0; }
}

int da_scale_plane_half(const uint8_t *src, int ss, uint8_t *dst, int ds, int w, int h) {
    // ScalePlane's historical void return became int in newer libyuv; the
    // x86_64 C ABI permits ignoring the return. Exact half-size positive
    // dimensions select its no-allocation 2x2 filter; no general scaling.
    static auto fn = symbol<void(*)(const uint8_t*,int,int,int,uint8_t*,int,int,int,int)>(yuv(), "ScalePlane");
    if (!fn || !src || !dst || w <= 0 || h <= 0 || w > INT32_MAX/2 || h > INT32_MAX/2 ||
        ss < 2*w || ds < w || ss > INT32_MAX/(2*h) || ds > INT32_MAX/h) return 0;
    // Refuse overlap; callers that support overlap stage the input first.
    const uintptr_t a = reinterpret_cast<uintptr_t>(src), b = reinterpret_cast<uintptr_t>(dst);
    const size_t an = size_t(2*h-1)*ss+2*w, bn = size_t(h-1)*ds+w;
    if ((a <= b && b-a < an) || (b < a && a-b < bn)) return 0;
    fn(src,ss,2*w,2*h,dst,ds,w,h,3); // kFilterBox: (a+b+c+d+2)/4.
    return 1;
}
int da_fill_argb(uint8_t *dst, int stride, int width, int height, const uint8_t color[4]) {
    static auto fn = symbol<int(*)(uint8_t*,int,int,int,int,int,uint32_t)>(yuv(), "ARGBRect");
    if (!fn || !dst || !color || width <= 0 || height <= 0 || width > INT32_MAX/4 || stride < 4*width || stride > INT32_MAX/height)
        return 0;
    uint32_t value;
    std::memcpy(&value, color, sizeof value); // libyuv uses little-endian packed bytes.
    return fn(dst,stride,0,0,width,height,value) == 0;
}
int da_permute_argb(const uint8_t *src, int ss, uint8_t *dst, int ds, int width, int height, const uint8_t map[4]) {
    static auto fn = symbol<int(*)(const uint8_t*,int,uint8_t*,int,const uint8_t*,int,int)>(yuv(), "ARGBShuffle");
    if (!fn || !src || !dst || !map || width <= 0 || height <= 0 || width > INT32_MAX/4 ||
        ss < 4*width || ds < 4*width || ss > INT32_MAX/height || ds > INT32_MAX/height) return 0;
    alignas(16) uint8_t shuffle[16];
    for (int i = 0; i < 4; ++i) {
        if (map[i] > 3) return 0;
        for (int p = 0; p < 4; ++p) shuffle[4*p+i] = uint8_t(4*p+map[i]);
    }
    return fn(src,ss,dst,ds,shuffle,width,height) == 0;
}
