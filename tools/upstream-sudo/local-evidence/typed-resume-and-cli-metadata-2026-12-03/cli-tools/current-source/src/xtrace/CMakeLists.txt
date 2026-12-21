project(xtrace)

set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fno-exceptions -fno-rtti -std=c++11")

add_definitions(-nostdinc -fvisibility=hidden)

include_directories(
	${CMAKE_CURRENT_SOURCE_DIR}/include
)

set(xtrace_sources
	xtracelib.cpp
	trampoline.S
	mach_trace.cpp
	bsd_trace.cpp
	mig_trace.cpp
	tls.cpp
	memory.cpp
	lock.cpp
	posix_spawn_args.cpp
	string.cpp
)

# The hooks are implemented for the Intel architectures only, so the library has those slices.
darling_archs(xtrace_archs FAMILY x86)
if (TARGET_x86_64)
	set(DYLIB_INSTALL_NAME "/usr/lib/darling/libxtrace.dylib")
	set(DARLING_LIB_ARCHS ${xtrace_archs})
	add_darling_library(xtracelib SHARED ${xtrace_sources})
	unset(DARLING_LIB_ARCHS)
	set_target_properties(xtracelib PROPERTIES OUTPUT_NAME "xtrace")
	target_link_libraries(xtracelib system)

	darling_install_guest_dylib(TARGET xtracelib NAME libxtrace.dylib
		DESTINATION usr/lib/darling COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
	install(FILES xtrace DESTINATION libexec/darling/usr/bin
	    PERMISSIONS
	    OWNER_READ OWNER_WRITE OWNER_EXECUTE
	    GROUP_READ GROUP_EXECUTE
	    WORLD_READ WORLD_EXECUTE
	    COMPONENT cli
	)
	darling_declare_guest_metadata(PATH usr/bin/xtrace TYPE file
		UID 0 GID 0 MODE 0755 COMPONENT cli)
endif (TARGET_x86_64)
