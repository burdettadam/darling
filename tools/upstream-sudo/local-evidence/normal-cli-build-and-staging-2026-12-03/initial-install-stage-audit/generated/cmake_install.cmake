# Install script for directory: /workspace/scratch/77906fa79d60/normal-cli-source

# Set the install prefix
if(NOT DEFINED CMAKE_INSTALL_PREFIX)
  set(CMAKE_INSTALL_PREFIX "/usr")
endif()
string(REGEX REPLACE "/$" "" CMAKE_INSTALL_PREFIX "${CMAKE_INSTALL_PREFIX}")

# Set the install configuration name.
if(NOT DEFINED CMAKE_INSTALL_CONFIG_NAME)
  if(BUILD_TYPE)
    string(REGEX REPLACE "^[^A-Za-z0-9_]+" ""
           CMAKE_INSTALL_CONFIG_NAME "${BUILD_TYPE}")
  else()
    set(CMAKE_INSTALL_CONFIG_NAME "Release")
  endif()
  message(STATUS "Install configuration: \"${CMAKE_INSTALL_CONFIG_NAME}\"")
endif()

# Set the component getting installed.
if(NOT CMAKE_INSTALL_COMPONENT)
  if(COMPONENT)
    message(STATUS "Install component: \"${COMPONENT}\"")
    set(CMAKE_INSTALL_COMPONENT "${COMPONENT}")
  else()
    set(CMAKE_INSTALL_COMPONENT)
  endif()
endif()

# Install shared libraries without execute permission?
if(NOT DEFINED CMAKE_INSTALL_SO_NO_EXE)
  set(CMAKE_INSTALL_SO_NO_EXE "1")
endif()

# Is this installation the result of a crosscompile?
if(NOT DEFINED CMAKE_CROSSCOMPILING)
  set(CMAKE_CROSSCOMPILING "TRUE")
endif()

# Set path to fallback-tool for dependency-resolution.
if(NOT DEFINED CMAKE_OBJDUMP)
  set(CMAKE_OBJDUMP "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-objdump")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  if ("$ENV{DESTDIR}" STREQUAL "")
		execute_process(COMMAND bash "/workspace/scratch/77906fa79d60/normal-cli-source/tools/shutdown-user.sh" "${CMAKE_INSTALL_PREFIX}"
			RESULT_VARIABLE DARLING_SHUTDOWN_RESULT)
		if (NOT DARLING_SHUTDOWN_RESULT STREQUAL "0")
			message(FATAL_ERROR "Running Darling containers could not be shut down; installation stopped")
		endif()
	endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/private" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/private/etc" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/private/var" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/private/tmp" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/private/var/tmp" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/Library" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/System" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/LaunchDaemons" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Volumes" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/bin" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/private/var/db" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/private/var/db/timezone" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/sbin" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/libexec" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/libexec/darling" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/sbin" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/share" TYPE DIRECTORY DIR_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  
	foreach (tmpdir private/tmp private/var/tmp)
		execute_process(COMMAND chmod 1777 "$ENV{DESTDIR}/usr/libexec/darling/${tmpdir}")
	endforeach ()

endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "private/etc" "${_symlink_dir}/etc"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/etc: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "private/var" "${_symlink_dir}/var"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/var: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/private/etc")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/Volumes/SystemRoot/etc/resolv.conf" "${_symlink_dir}/resolv.conf"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/resolv.conf: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/private/etc")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/Volumes/SystemRoot/etc/machine-id" "${_symlink_dir}/machine-id"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/machine-id: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/private/etc")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/Volumes/SystemRoot/etc/nsswitch.conf" "${_symlink_dir}/nsswitch.conf"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/nsswitch.conf: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/System/Volumes")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "../.." "${_symlink_dir}/Data"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/Data: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/Volumes" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/Volumes/SystemRoot" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/Volumes")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/" "${_symlink_dir}/DarlingEmulatedDrive"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/DarlingEmulatedDrive: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/proc" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/var/root" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/var/run" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/var/run")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/dev/log" "${_symlink_dir}/syslog"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/syslog: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/local" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/local/share" TYPE DIRECTORY FILES "")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/Volumes/SystemRoot/dev" "${_symlink_dir}/dev"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/dev: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "private/tmp" "${_symlink_dir}/tmp"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/tmp: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/private/etc")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/proc/self/mounts" "${_symlink_dir}/mtab"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/mtab: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/private/etc")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/Volumes/SystemRoot/etc/localtime" "${_symlink_dir}/localtime"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/localtime: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/usr/share")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/Volumes/SystemRoot/usr/share/zoneinfo" "${_symlink_dir}/zoneinfo"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/zoneinfo: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/private/var/db/timezone")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "/usr/share/zoneinfo" "${_symlink_dir}/zoneinfo"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/zoneinfo: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/Library/Preferences" TYPE DIRECTORY FILES "")
endif()

if(NOT CMAKE_INSTALL_LOCAL_ONLY)
  # Include the install script for the subdirectory.
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/cmake_install.cmake")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/CMakeFiles/guest-metadata/install-cli.json.cmake")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/CMakeFiles/guest-metadata/install-cli_gui_common.json.cmake")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/CMakeFiles/guest-metadata/install-core.json.cmake")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/CMakeFiles/guest-metadata/install-core_native.json.cmake")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "system" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/CMakeFiles/guest-metadata/install-system.json.cmake")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/CMakeFiles/guest-metadata/install-generation.manifest.cmake")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/CMakeFiles/guest-metadata/install-payloads.cmake")
endif()

string(REPLACE ";" "\n" CMAKE_INSTALL_MANIFEST_CONTENT
       "${CMAKE_INSTALL_MANIFEST_FILES}")
if(CMAKE_INSTALL_LOCAL_ONLY)
  file(WRITE "/workspace/scratch/77906fa79d60/normal-cli-build/install_local_manifest.txt"
     "${CMAKE_INSTALL_MANIFEST_CONTENT}")
endif()
if(CMAKE_INSTALL_COMPONENT)
  if(CMAKE_INSTALL_COMPONENT MATCHES "^[a-zA-Z0-9_.+-]+$")
    set(CMAKE_INSTALL_MANIFEST "install_manifest_${CMAKE_INSTALL_COMPONENT}.txt")
  else()
    string(MD5 CMAKE_INST_COMP_HASH "${CMAKE_INSTALL_COMPONENT}")
    set(CMAKE_INSTALL_MANIFEST "install_manifest_${CMAKE_INST_COMP_HASH}.txt")
    unset(CMAKE_INST_COMP_HASH)
  endif()
else()
  set(CMAKE_INSTALL_MANIFEST "install_manifest.txt")
endif()

if(NOT CMAKE_INSTALL_LOCAL_ONLY)
  file(WRITE "/workspace/scratch/77906fa79d60/normal-cli-build/${CMAKE_INSTALL_MANIFEST}"
     "${CMAKE_INSTALL_MANIFEST_CONTENT}")
endif()
