project(unxip)

add_definitions(-nostdinc)

if(DARLING_ARCHIVE_CONSOLIDATION)
    add_darling_executable(xip_extract_cpio xip_extract_cpio_archive.c)
    target_link_libraries(xip_extract_cpio system darling_xar_archive)
else()
    add_darling_executable(xip_extract_cpio xip_extract_cpio.c)
    target_link_libraries(xip_extract_cpio system lzma xar)
endif()

install(TARGETS xip_extract_cpio DESTINATION libexec/darling/usr/libexec
	PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
	COMPONENT cli)
darling_declare_guest_metadata(PATH usr/libexec/xip_extract_cpio TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli)
install(PROGRAMS unxip DESTINATION libexec/darling/usr/bin
	PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
	COMPONENT cli)
darling_declare_guest_metadata(PATH usr/bin/unxip TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli)

