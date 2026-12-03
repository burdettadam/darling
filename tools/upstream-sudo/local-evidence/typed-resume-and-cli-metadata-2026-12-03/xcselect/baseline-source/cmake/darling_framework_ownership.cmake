# SPDX-License-Identifier: GPL-3.0-or-later
include_guard(GLOBAL)
include(darling_guest_metadata)
include(InstallSymlink)

# The parent producer owns these two shared objects. Children opt in only after
# this exact physical parent/version/component has been declared. This is not a
# global duplicate-suppression mechanism; every declaration remains strict.
function(darling_install_framework_children)
	set(keys ROOT PARENT VERSION COMPONENT CURRENT_VERSION)
	set(seen)
	set(index 0)
	set(field_CURRENT_VERSION FALSE)
	while(index LESS ARGC)
		set(key "${ARGV${index}}")
		list(FIND keys "${key}" allowed)
		list(FIND seen "${key}" repeated)
		if(allowed EQUAL -1 OR NOT repeated EQUAL -1)
			message(FATAL_ERROR "Guest framework ownership: unknown or repeated argument ${key}")
		endif()
		list(APPEND seen "${key}")
		math(EXPR index "${index} + 1")
		if(key STREQUAL "CURRENT_VERSION")
			set(field_CURRENT_VERSION TRUE)
		else()
			if(index GREATER_EQUAL ARGC)
				message(FATAL_ERROR "Guest framework ownership: missing value for ${key}")
			endif()
			set(field_${key} "${ARGV${index}}")
			math(EXPR index "${index} + 1")
		endif()
	endwhile()
	foreach(key ROOT PARENT VERSION COMPONENT)
		if(NOT DEFINED field_${key} OR "${field_${key}}" STREQUAL "")
			message(FATAL_ERROR "Guest framework ownership: explicit ${key} is required")
		endif()
	endforeach()
	# Names are literal components, not paths or generator expressions. The final
	# declaration validates the entire physical root before any install rule.
	foreach(key PARENT VERSION)
		_darling_guest_metadata_text("${field_${key}}" "${key}" 255)
		if(NOT "${field_${key}}" MATCHES "^[A-Za-z0-9_ .+-]+$" OR "${field_${key}}" MATCHES "^\\.\\.?$")
			message(FATAL_ERROR "Guest framework ownership: ${key} must be a literal name")
		endif()
	endforeach()
	if(NOT "${field_ROOT}" MATCHES "^[A-Za-z0-9_ .+/-]+$")
		message(FATAL_ERROR "Guest framework ownership: ROOT must be a literal relative path")
	endif()
	set(parent "${field_ROOT}/${field_PARENT}.framework")
	set(children "${parent}/Versions/${field_VERSION}/Frameworks")
	darling_declare_guest_metadata(PATH "${children}" TYPE directory
		UID 0 GID 0 MODE 0755 COMPONENT "${field_COMPONENT}")
	install(DIRECTORY DESTINATION "libexec/darling/${children}"
		DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
		COMPONENT "${field_COMPONENT}")
	if(field_CURRENT_VERSION)
		darling_declare_guest_metadata(PATH "${parent}/Frameworks" TYPE symlink
			UID 0 GID 0 MODE 0777 COMPONENT "${field_COMPONENT}"
			TARGET "Versions/Current/Frameworks")
		InstallSymlink("Versions/Current/Frameworks"
			"${CMAKE_INSTALL_PREFIX}/libexec/darling/${parent}/Frameworks"
			COMPONENT "${field_COMPONENT}")
	endif()
	string(SHA256 owner_key "${children}")
	set_property(GLOBAL PROPERTY "_DARLING_FRAMEWORK_CHILD_OWNER_${owner_key}" "${field_COMPONENT}")
endfunction()

function(_darling_require_framework_children_owner root parent version component)
	string(REGEX REPLACE "^/" "" relative_root "${root}")
	set(children "${relative_root}/${parent}.framework/Versions/${version}/Frameworks")
	string(SHA256 owner_key "${children}")
	get_property(owner GLOBAL PROPERTY "_DARLING_FRAMEWORK_CHILD_OWNER_${owner_key}")
	if(NOT "${owner}" STREQUAL "${component}" OR "${owner}" STREQUAL "")
		message(FATAL_ERROR "Guest framework ownership: missing matching parent owner for ${children} in ${component}")
	endif()
endfunction()
