project(tools)

if (COMPONENT_cli)
	set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "cli")
	include("${CMAKE_SOURCE_DIR}/cmake/darling_sudo_provider.cmake")

	add_darling_executable(sw_vers sw_vers.c)
	add_darling_executable(system_profiler system_profiler.c)
	if(DARLING_SUDO_BUILD_SHIM)
		add_darling_executable(sudo sudo.c)
		install(TARGETS sudo DESTINATION libexec/darling/usr/bin)
	endif()
	add_darling_executable(codesign codesign.c)
	add_darling_executable(dsmemberutil dsmemberutil.c)
	add_darling_executable(softwareupdate softwareupdate.c)
	add_darling_executable(spctl spctl.c)
	add_darling_executable(darpath darpath.c)

	install(TARGETS sw_vers codesign dsmemberutil darpath DESTINATION libexec/darling/usr/bin)
	install(TARGETS softwareupdate spctl system_profiler DESTINATION libexec/darling/usr/sbin)

	target_link_libraries(sw_vers CoreFoundation)
	target_link_libraries(system_profiler CoreFoundation)
endif()

if (COMPONENT_gui)
	set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "gui")

	add_darling_executable(open open.m)
	target_link_libraries(open CoreServices Foundation AppKit)
	install(TARGETS open DESTINATION libexec/darling/usr/bin)
endif()
