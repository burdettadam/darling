if (NOT DARLING_BUILD_MACHO)
	return()
endif()
set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "core")

include(darling_clt_directories)
darling_install_guest_clt_directories()

if (COMPONENT_cli)
	set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "cli")

	add_subdirectory(clt)
endif()
