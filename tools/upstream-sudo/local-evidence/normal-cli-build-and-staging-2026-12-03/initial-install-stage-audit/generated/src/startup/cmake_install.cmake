# Install script for directory: /workspace/scratch/77906fa79d60/normal-cli-source/src/startup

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

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/bin" TYPE EXECUTABLE PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE SETUID FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/darling")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/bin/darling" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/bin/darling")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/bin/darling")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/CMakeFiles/darling.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/darling-binfmt")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/bin/darling-binfmt" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/bin/darling-binfmt")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/bin/darling-binfmt")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/CMakeFiles/darling-binfmt.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/share/darling/binfmt" TYPE FILE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/darling.conf")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/darpath")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/bin/darpath" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/bin/darpath")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/bin/darpath")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "core_native" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/CMakeFiles/darpath_host.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(NOT CMAKE_INSTALL_LOCAL_ONLY)
  # Include the install script for each subdirectory.
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/mldr/cmake_install.cmake")

endif()

string(REPLACE ";" "\n" CMAKE_INSTALL_MANIFEST_CONTENT
       "${CMAKE_INSTALL_MANIFEST_FILES}")
if(CMAKE_INSTALL_LOCAL_ONLY)
  file(WRITE "/workspace/scratch/77906fa79d60/normal-cli-build/src/startup/install_local_manifest.txt"
     "${CMAKE_INSTALL_MANIFEST_CONTENT}")
endif()
