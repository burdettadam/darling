# Install script for directory: /workspace/scratch/77906fa79d60/normal-cli-source/src/external/basic_cmds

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

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/mesg")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mesg" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mesg")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mesg")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/CMakeFiles/mesg.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/uudecode")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/uudecode" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/uudecode")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/uudecode")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/CMakeFiles/uudecode.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/uuencode")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/uuencode" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/uuencode")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/uuencode")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/CMakeFiles/uuencode.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE SETGID WORLD_READ WORLD_EXECUTE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/write")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/write" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/write")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/write")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/CMakeFiles/write.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/share/man/man1" TYPE FILE FILES
    "/workspace/scratch/77906fa79d60/normal-cli-source/src/external/basic_cmds/mesg/mesg.1"
    "/workspace/scratch/77906fa79d60/normal-cli-source/src/external/basic_cmds/uudecode/uudecode.1"
    "/workspace/scratch/77906fa79d60/normal-cli-source/src/external/basic_cmds/uuencode/uuencode.1"
    "/workspace/scratch/77906fa79d60/normal-cli-source/src/external/basic_cmds/write/write.1"
    )
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/share/man/man5" TYPE FILE FILES "/workspace/scratch/77906fa79d60/normal-cli-source/src/external/basic_cmds/uuencode/uuencode.5")
endif()

string(REPLACE ";" "\n" CMAKE_INSTALL_MANIFEST_CONTENT
       "${CMAKE_INSTALL_MANIFEST_FILES}")
if(CMAKE_INSTALL_LOCAL_ONLY)
  file(WRITE "/workspace/scratch/77906fa79d60/normal-cli-build/src/external/basic_cmds/install_local_manifest.txt"
     "${CMAKE_INSTALL_MANIFEST_CONTENT}")
endif()
