project(quit)

set(DYLIB_INSTALL_NAME "/usr/lib/libquit.dylib")
set(DYLIB_COMPAT_VERSION "1.0.0")
set(DYLIB_CURRENT_VERSION "1.0.0")

include_directories(${CMAKE_CURRENT_SOURCE_DIR}/include)

add_darling_library(quit SHARED
    src/quit.c
)
make_fat(quit)
target_link_libraries(quit system)
darling_install_guest_dylib(TARGET quit NAME libquit.dylib
	DESTINATION usr/lib COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
