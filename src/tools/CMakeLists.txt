project(tools)

if (COMPONENT_cli)
	set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "cli")
	include("${CMAKE_SOURCE_DIR}/cmake/darling_sudo_provider.cmake")

	add_darling_executable(sw_vers sw_vers.c)
	add_darling_executable(system_profiler system_profiler.c)
	if(DARLING_SUDO_BUILD_SHIM)
		add_darling_executable(sudo sudo.c)
		install(TARGETS sudo DESTINATION libexec/darling/usr/bin)
		darling_declare_guest_metadata(PATH usr/bin/sudo TYPE file UID 0 GID 0 MODE 0755 COMPONENT cli)
	elseif(DARLING_SUDO_PROVIDER STREQUAL "qualified-stage")
		include(darling_runtime_file_metadata)
		darling_declare_sudo_documentation()
		darling_declare_sudo_runtime_metadata()
		# Only the provider that passed selection can contribute ownership
		# declarations when the full installation is composed.
		set_property(DIRECTORY PROPERTY DARLING_SUDO_STAGE_SELECTED TRUE)
	endif()
	# the signature layout is written by the host tool's source: compiled in as a library with CommonCrypto for SHA-256
	add_darling_executable(codesign
		codesign/codesign.c
		codesign/signature.c
		codesign/bundle.c
		codesign/certificate.c
		codesign/rules.c
		../buildtools/adhoc-sign.c
		entitlements/entitlements-der.c
		entitlements/entitlements-plist.c)
	target_compile_definitions(codesign PRIVATE ADHOC_SIGN_LIBRARY)
	add_darling_executable(dsmemberutil dsmemberutil.c)
	add_darling_executable(softwareupdate softwareupdate.c)
	add_darling_executable(spctl spctl.c)
	add_darling_executable(darpath darpath.c darpath-map.c)
	add_darling_executable(derq derq.c entitlements/entitlements-der.c entitlements/entitlements-plist.c)

	install(TARGETS sw_vers codesign dsmemberutil darpath derq DESTINATION libexec/darling/usr/bin)
	install(TARGETS softwareupdate spctl system_profiler DESTINATION libexec/darling/usr/sbin)
	foreach(program IN ITEMS sw_vers codesign dsmemberutil darpath derq)
		darling_declare_guest_metadata(PATH "usr/bin/${program}" TYPE file UID 0 GID 0 MODE 0755 COMPONENT cli)
	endforeach()
	foreach(program IN ITEMS softwareupdate spctl system_profiler)
		darling_declare_guest_metadata(PATH "usr/sbin/${program}" TYPE file UID 0 GID 0 MODE 0755 COMPONENT cli)
	endforeach()

	target_link_libraries(sw_vers CoreFoundation)
	target_link_libraries(system_profiler CoreFoundation IOKit)
	target_link_libraries(derq CoreFoundation)
	target_link_libraries(codesign CoreFoundation Security)
endif()

if (COMPONENT_gui)
	set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "gui")

	add_darling_executable(open open.m)
	target_link_libraries(open CoreServices Foundation AppKit)
	install(TARGETS open DESTINATION libexec/darling/usr/bin)
	darling_declare_guest_metadata(PATH usr/bin/open TYPE file UID 0 GID 0 MODE 0755 COMPONENT gui)

	# libdarlinguidebug and darling-uidebug: an inspector for AppKit applications, for developers
	if (DARLING_BUILD_UIDEBUG)
		add_subdirectory(darling-uidebug)
	endif()
endif()
