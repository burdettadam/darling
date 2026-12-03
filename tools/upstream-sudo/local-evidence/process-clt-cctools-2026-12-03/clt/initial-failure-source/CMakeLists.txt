cmake_minimum_required(VERSION 3.13)
project(guest_metadata_fixture NONE)
set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)
include([[/workspace/scratch/8c7f57c41726/darling/cmake/darling_guest_metadata.cmake]])
include([[/workspace/scratch/8c7f57c41726/darling/cmake/InstallSymlink.cmake]])
set(DARLING_ANDROID_HOST FALSE)
install(DIRECTORY DESTINATION libexec/darling/private)
install(DIRECTORY DESTINATION libexec/darling/private/etc)
install(DIRECTORY DESTINATION libexec/darling/private/var)
install(DIRECTORY DESTINATION libexec/darling/private/tmp)
install(DIRECTORY DESTINATION libexec/darling/private/var/tmp)

# Shared physical ancestors have one explicit owner in the core catalog, even
# when their children are installed by cli, gui or core_native. These are
# authored guest values; native creation/ownership never supplies metadata.
foreach(guest_directory IN ITEMS
	Library System System/Library System/Library/LaunchDaemons System/Volumes
	bin private/var/db private/var/db/timezone sbin
	usr/bin usr/libexec usr/libexec/darling usr/sbin usr/share)
	install(DIRECTORY DESTINATION "libexec/darling/${guest_directory}"
		DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
		COMPONENT core)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 0755 COMPONENT core)
endforeach()

# As on macOS, the shared temporary directories are world-writable with the sticky bit (the install
# command has no way to name the sticky bit, so it is set afterwards).
install(CODE "
	foreach (tmpdir private/tmp private/var/tmp)
		execute_process(COMMAND chmod 1777 \"\$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/\${tmpdir}\")
	endforeach ()
")
InstallSymlink(private/etc ${CMAKE_INSTALL_PREFIX}/libexec/darling/etc)
InstallSymlink(private/var ${CMAKE_INSTALL_PREFIX}/libexec/darling/var)

# Follow the host's resolver configuration, so that local DNS stubs and
# network changes apply in the guest. A copy edited inside a prefix stays
# in the prefix's own layer and takes precedence over this link.
InstallSymlink(/Volumes/SystemRoot/etc/resolv.conf ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/resolv.conf)
InstallSymlink(/Volumes/SystemRoot/etc/machine-id ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/machine-id)
InstallSymlink(/Volumes/SystemRoot/etc/nsswitch.conf ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/nsswitch.conf)

# The data volume of a macOS system holds the user's files. Here it is the same
# tree as the root, so paths under /System/Volumes/Data resolve as expected.
InstallSymlink(../.. ${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Volumes/Data)

install(DIRECTORY DESTINATION libexec/darling/Volumes)
install(DIRECTORY DESTINATION libexec/darling/Volumes/SystemRoot)
InstallSymlink(/ ${CMAKE_INSTALL_PREFIX}/libexec/darling/Volumes/DarlingEmulatedDrive)

install(DIRECTORY DESTINATION libexec/darling/proc)

install(DIRECTORY DESTINATION libexec/darling/var/root)
install(DIRECTORY DESTINATION libexec/darling/var/run)
InstallSymlink(/dev/log ${CMAKE_INSTALL_PREFIX}/libexec/darling/var/run/syslog)

install(DIRECTORY DESTINATION libexec/darling/usr)
install(DIRECTORY DESTINATION libexec/darling/usr/local)
install(DIRECTORY DESTINATION libexec/darling/usr/local/share)

InstallSymlink(/Volumes/SystemRoot/dev ${CMAKE_INSTALL_PREFIX}/libexec/darling/dev)
InstallSymlink(private/tmp ${CMAKE_INSTALL_PREFIX}/libexec/darling/tmp)

# An Android host has no /tmp and an application's temporary directory differs per application (its
# cache directory; $PREFIX/tmp under Termux). The guest's /private/tmp therefore stays a directory in the
# image, and the launcher links it to the host's temporary directory when it starts (see
# src/startup/launcher-tmp.c): TMPDIR as the launcher was started with it, or DARLING_ANDROID_TMPDIR.
set(DARLING_ANDROID_TMPDIR "" CACHE PATH "Android builds: host directory to use as the guest's /private/tmp when TMPDIR is not usable")
if (DARLING_ANDROID_HOST)
	# Host paths of the installation (/data/... on Android) resolve in the guest through a link named
	# like the host's first path component.
	darling_host_root_segment("${CMAKE_INSTALL_PREFIX}" DARLING_ANDROID_HOST_ROOT_SEGMENT)
	if (NOT DARLING_ANDROID_HOST_ROOT_SEGMENT STREQUAL "")
		InstallSymlink(/Volumes/SystemRoot/${DARLING_ANDROID_HOST_ROOT_SEGMENT} ${CMAKE_INSTALL_PREFIX}/libexec/darling/${DARLING_ANDROID_HOST_ROOT_SEGMENT})
	endif()
endif()

InstallSymlink(/proc/self/mounts ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/mtab)
#InstallSymlink(/Volumes/SystemRoot/etc/passwd ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/passwd)
#InstallSymlink(/Volumes/SystemRoot/etc/group ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/group)
InstallSymlink(/Volumes/SystemRoot/etc/localtime ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc/localtime)

InstallSymlink(/Volumes/SystemRoot/usr/share/zoneinfo ${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/share/zoneinfo)
# macOS 10.13 and later keep the zone files in /var/db/timezone/zoneinfo, which
# libc and applications that read zone files themselves open. Point it at the
# zone directory above, so every reader finds the same data.
InstallSymlink(/usr/share/zoneinfo ${CMAKE_INSTALL_PREFIX}/libexec/darling/private/var/db/timezone/zoneinfo)

install(DIRECTORY DESTINATION libexec/darling/Library/Preferences)

# Explicit intended guest metadata for the literal base-image declarations above.
# These are physical names in the lower image, not guest aliases: installation
# through var/root and var/run reaches private/var/root and private/var/run.
# No metadata is inferred from native ownership, modes, host exports, or names.
# Unlisted objects (including other producers' implicit parents and the Android-only link) remain
# outside this partial declaration catalog. Nothing consumes it as authority yet.
foreach(guest_directory IN ITEMS
	private private/etc private/var Volumes Volumes/SystemRoot proc
	private/var/root private/var/run usr usr/local usr/local/share Library/Preferences)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 0755 COMPONENT core)
endforeach()
foreach(guest_directory IN ITEMS private/tmp private/var/tmp)
	darling_declare_guest_metadata(PATH "${guest_directory}" TYPE directory
		UID 0 GID 0 MODE 1777 COMPONENT core)
endforeach()
darling_declare_guest_metadata(PATH etc TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET private/etc)
darling_declare_guest_metadata(PATH var TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET private/var)
darling_declare_guest_metadata(PATH tmp TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET private/tmp)
darling_declare_guest_metadata(PATH dev TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/dev)
darling_declare_guest_metadata(PATH private/etc/resolv.conf TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/resolv.conf)
darling_declare_guest_metadata(PATH private/etc/machine-id TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/machine-id)
darling_declare_guest_metadata(PATH private/etc/nsswitch.conf TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/nsswitch.conf)
darling_declare_guest_metadata(PATH System/Volumes/Data TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET ../..)
darling_declare_guest_metadata(PATH Volumes/DarlingEmulatedDrive TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /)
darling_declare_guest_metadata(PATH private/var/run/syslog TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /dev/log)
darling_declare_guest_metadata(PATH private/etc/mtab TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /proc/self/mounts)
darling_declare_guest_metadata(PATH private/etc/localtime TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/etc/localtime)
darling_declare_guest_metadata(PATH usr/share/zoneinfo TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /Volumes/SystemRoot/usr/share/zoneinfo)
darling_declare_guest_metadata(PATH private/var/db/timezone/zoneinfo TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET /usr/share/zoneinfo)

set(CMAKE_MODULE_PATH [[/workspace/scratch/8c7f57c41726/darling/cmake]])
set(DARLING_BUILD_MACHO TRUE)
set(COMPONENT_cli TRUE)
enable_language(C)
set(CLT_INSTALL_STANDIN "${CMAKE_CURRENT_BINARY_DIR}/clt-standin.c")
file(WRITE "${CLT_INSTALL_STANDIN}" "int main(void) { return 0; }\n")
function(add_darling_executable target)
add_executable(${target} "${CLT_INSTALL_STANDIN}")
endfunction()
file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/selection/clt")
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/selection/CMakeLists.txt" [[if (NOT DARLING_BUILD_MACHO)
	return()
endif()
set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "core")

include(darling_clt_directories)
darling_install_guest_clt_directories()

if (COMPONENT_cli)
	set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "cli")

	add_subdirectory(clt)
endif()
]])
file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/selection/clt/CMakeLists.txt" [[project(clt)

set(CLT_ROOT libexec/darling/Library/Developer/DarlingCLT)

# Core installs and declares the shared DarlingCLT directories.

add_definitions(-DDEBUG)

add_darling_executable(xcrun_clt xcrun.c)
set_target_properties(xcrun_clt PROPERTIES OUTPUT_NAME xcrun)
install(TARGETS xcrun_clt DESTINATION ${CLT_ROOT}/usr/bin
	PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
	COMPONENT cli)
darling_declare_guest_metadata(PATH Library/Developer/DarlingCLT/usr/bin/xcrun TYPE file
	UID 0 GID 0 MODE 0755 COMPONENT cli)
]])
add_subdirectory(selection)
darling_install_guest_metadata_declarations()
