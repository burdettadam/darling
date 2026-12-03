project(ScreenReader)

set(DYLIB_INSTALL_NAME "/usr/lib/libScreenReader.dylib")
set(DYLIB_COMPAT_VERSION "1.0.0")
set(DYLIB_CURRENT_VERSION "1.0.0")

add_darling_library(ScreenReader SHARED
    src/ScreenReader.c
)
make_fat(ScreenReader)
target_link_libraries(ScreenReader system)
darling_install_guest_dylib(TARGET ScreenReader NAME libScreenReader.dylib
	DESTINATION usr/lib COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
