# Install script for directory: /workspace/scratch/77906fa79d60/normal-cli-source/src/frameworks/CoreServices/src/FSEvents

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

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/System/Library/Frameworks/CoreServices.framework")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "Versions/Current/Frameworks" "${_symlink_dir}/Frameworks"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/Frameworks: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/FSEvents.framework/Versions/A" TYPE SHARED_LIBRARY FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/frameworks/CoreServices/src/FSEvents/FSEvents")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/FSEvents.framework/Versions/A/FSEvents" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/FSEvents.framework/Versions/A/FSEvents")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/FSEvents.framework/Versions/A/FSEvents")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/frameworks/CoreServices/src/FSEvents/CMakeFiles/FSEvents.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/FSEvents.framework/Versions")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "A" "${_symlink_dir}/Current"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/Current: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/FSEvents.framework")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "Versions/Current/FSEvents" "${_symlink_dir}/FSEvents"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/FSEvents: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/sbin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/frameworks/CoreServices/src/FSEvents/fseventsd")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/sbin/fseventsd" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/sbin/fseventsd")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/sbin/fseventsd")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/frameworks/CoreServices/src/FSEvents/CMakeFiles/fseventsd.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli_gui_common" OR NOT CMAKE_INSTALL_COMPONENT)
  execute_process(
		COMMAND
				/usr/sbin/setcap
				cap_sys_admin+ep
				"$ENV{DESTDIR}//usr/libexec/darling/usr/sbin/fseventsd"
		RESULT_VARIABLE
				_SETCAP_RESULT
		)
		if( _SETCAP_RESULT )
				message( WARNING "setcap failed (${_SETCAP_RESULT}).")
		endif()
endif()

string(REPLACE ";" "\n" CMAKE_INSTALL_MANIFEST_CONTENT
       "${CMAKE_INSTALL_MANIFEST_FILES}")
if(CMAKE_INSTALL_LOCAL_ONLY)
  file(WRITE "/workspace/scratch/77906fa79d60/normal-cli-build/src/frameworks/CoreServices/src/FSEvents/install_local_manifest.txt"
     "${CMAKE_INSTALL_MANIFEST_CONTENT}")
endif()
