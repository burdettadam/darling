project(vDSP)

set(DYLIB_INSTALL_NAME "/System/Library/Frameworks/Accelerate.framework/Versions/A/Frameworks/vecLib.framework/Versions/A/libvDSP.dylib")
set(DYLIB_COMPAT_VERSION "1.0.0")
set(DYLIB_CURRENT_VERSION "671.250.4")

add_darling_library(vDSP SHARED
	src/vDSP.c
	src/extrema.c
	src/arith.c
	src/reduce.c
	src/conv.c
	src/biquad.c
	src/biquadm.c
	src/convert.c
	src/fft.c
	src/vDSP_legacy.c
)
# PocketFFT is bundled source, so the x86_64 guest can use it directly.
# Build a private static library using the same libc++ configuration as ImageIO's
# ASTC codec; other slices retain their existing implementation.
if (DARLING_ACCELERATE_BACKENDS AND DARLING_ACCELERATE_DIRECT_POCKETFFT
    AND CMAKE_SYSTEM_PROCESSOR STREQUAL "x86_64" AND "x86_64" IN_LIST DARLING_ARCHS)
    set(_pocketfft_dir "${CMAKE_SOURCE_DIR}/src/startup/mldr/host-accelerate")
    add_darling_static_library(darling_vdsp_pocketfft FAT SOURCES "${_pocketfft_dir}/pocketfft-adapter.cpp")
    target_include_directories(darling_vdsp_pocketfft BEFORE PRIVATE
        "${CMAKE_SOURCE_DIR}/src/external/libcxx/include")
    target_compile_definitions(darling_vdsp_pocketfft PRIVATE
        DARLING_ACCELERATE_DIRECT_POCKETFFT=1 _LIBC_NO_FEATURE_VERIFICATION)
    target_compile_options(darling_vdsp_pocketfft PRIVATE
        -std=c++14 -fexceptions -O2 -ffp-contract=off -fvisibility=hidden -fvisibility-inlines-hidden)
    target_compile_definitions(vDSP PRIVATE DARLING_ACCELERATE_DIRECT_POCKETFFT=1)
    target_link_libraries(vDSP darling_vdsp_pocketfft cxx)
endif()

# Audio code calls these on realtime threads.
target_compile_options(vDSP PRIVATE -O2)
make_fat(vDSP)
target_link_libraries(vDSP system)
install(TARGETS vDSP DESTINATION libexec/darling/usr/lib)

set_property(TARGET vDSP PROPERTY DYLIB_INSTALL_NAME ${DYLIB_INSTALL_NAME})
set_property(TARGET vDSP PROPERTY DYLIB_BUILD_NAME libvDSP.dylib)
install(TARGETS vDSP DESTINATION libexec/darling/System/Library/Frameworks/Accelerate.framework/Versions/A/Frameworks/vecLib.framework/Versions/A)
InstallSymlink(
	Versions/A/libvDSP.dylib
	${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/Accelerate.framework/Versions/A/Frameworks/vecLib.framework/libvDSP.dylib
)
