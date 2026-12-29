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
# PocketFFT is a bundled, architecture-independent dependency of vDSP.
# Use the same private static-library/libc++ configuration as ImageIO's ASTC
# codec; every enabled Mach-O slice gets the same general DFT implementation.
add_darling_static_library(darling_vdsp_pocketfft FAT SOURCES pocketfft/pocketfft-adapter.cpp)
target_include_directories(darling_vdsp_pocketfft BEFORE PRIVATE
    "${CMAKE_SOURCE_DIR}/src/external/libcxx/include")
target_compile_definitions(darling_vdsp_pocketfft PRIVATE _LIBC_NO_FEATURE_VERIFICATION)
target_compile_options(darling_vdsp_pocketfft PRIVATE
    -std=c++14 -fexceptions -O2 -ffp-contract=off -fvisibility=hidden -fvisibility-inlines-hidden)
target_link_libraries(vDSP darling_vdsp_pocketfft cxx)
install(FILES pocketfft/vendor/LICENSE.md pocketfft/vendor/NOTICE
    DESTINATION share/licenses/darling-pocketfft)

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

accelerate_ppc_dylib(vDSP
	SOURCES src/vDSP.c src/extrema.c src/arith.c src/reduce.c src/conv.c src/biquad.c src/biquadm.c src/convert.c src/fft.c src/vDSP_legacy.c)
