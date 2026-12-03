project(vchroot)
include(darling_exe)

add_definitions(-nostdinc)

add_darling_executable(vchroot vchroot.c)
target_link_libraries(vchroot system)
install(TARGETS vchroot DESTINATION libexec/darling/usr/libexec/darling)
darling_declare_guest_metadata(PATH usr/libexec/darling/vchroot TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)

