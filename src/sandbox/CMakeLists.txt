project(libsandbox)

set(DYLIB_INSTALL_NAME "/usr/lib/system/libsystem_sandbox.dylib")
add_circular(system_sandbox FAT
	SOURCES
	sandbox.c

	SIBLINGS
		system_dyld
	DEPENDENCIES
		system_c
		system_kernel
		system_malloc
		platform
)

darling_install_guest_dylib(TARGET system_sandbox NAME libsystem_sandbox.dylib
	DESTINATION usr/lib/system COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
