# Install script for directory: /workspace/scratch/77906fa79d60/normal-cli-source/src/xcselect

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
  if("${CMAKE_INSTALL_CONFIG_NAME}" STREQUAL "Release")
    include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/guest-library-install/ed2bacb67d951dce21b8b225dce8c4d2e31b6fad9e52c8f593ee658f6f71c5f3-0.cmake")
else()
    message(FATAL_ERROR "Guest library installation: selected configuration has no authored guard")
endif()

endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/lib" TYPE SHARED_LIBRARY PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/libxcselect.dylib")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/lib/libxcselect.dylib" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/lib/libxcselect.dylib")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/lib/libxcselect.dylib")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/xcrun")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcrun" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcrun")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcrun")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/xcrun.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/xcode-select")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcode-select" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcode-select")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcode-select")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/xcode-select.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/libexec/darling" TYPE PROGRAM FILES "/workspace/scratch/77906fa79d60/normal-cli-source/src/xcselect/clt_install.py")
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/BuildStrings")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/BuildStrings" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/BuildStrings")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/BuildStrings")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/BuildStrings_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CpMac")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/CpMac" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/CpMac")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/CpMac")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/CpMac_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/DeRez")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/DeRez" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/DeRez")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/DeRez")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/DeRez_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/GetFileInfo")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/GetFileInfo" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/GetFileInfo")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/GetFileInfo")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/GetFileInfo_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/MergePef")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/MergePef" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/MergePef")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/MergePef")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/MergePef_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/MvMac")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/MvMac" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/MvMac")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/MvMac")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/MvMac_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ResMerger")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ResMerger" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ResMerger")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ResMerger")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ResMerger_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/Rez")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/Rez" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/Rez")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/Rez")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/Rez_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/RezDet")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/RezDet" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/RezDet")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/RezDet")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/RezDet_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/RezWack")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/RezWack" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/RezWack")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/RezWack")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/RezWack_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/SetFile")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/SetFile" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/SetFile")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/SetFile")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/SetFile_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/SplitForks")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/SplitForks" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/SplitForks")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/SplitForks")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/SplitForks_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/UnRezWack")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/UnRezWack" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/UnRezWack")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/UnRezWack")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/UnRezWack_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ar")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ar" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ar")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ar")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ar_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/as")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/as" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/as")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/as")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/as_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/asa")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/asa" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/asa")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/asa")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/asa_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/bison")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/bison" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/bison")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/bison")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/bison_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/clang")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/clang" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/clang")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/clang")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/clang_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/clang++")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/clang++" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/clang++")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/clang++")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/clang++_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/cmpdylib")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/cmpdylib" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/cmpdylib")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/cmpdylib")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/cmpdylib_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/codesign_allocate")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/codesign_allocate" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/codesign_allocate")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/codesign_allocate")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/codesign_allocate_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/cpp")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/cpp" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/cpp")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/cpp")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/cpp_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ctags")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ctags" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ctags")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ctags")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ctags_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ctf_insert")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ctf_insert" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ctf_insert")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ctf_insert")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ctf_insert_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/dsymutil")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/dsymutil" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/dsymutil")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/dsymutil")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/dsymutil_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/dwarfdump")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/dwarfdump" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/dwarfdump")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/dwarfdump")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/dwarfdump_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/flex")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/flex" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/flex")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/flex")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/flex_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/flex++")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/flex++" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/flex++")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/flex++")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/flex++_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/g++")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/g++" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/g++")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/g++")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/g++_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/gatherheaderdoc")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gatherheaderdoc" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gatherheaderdoc")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gatherheaderdoc")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/gatherheaderdoc_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/gcc")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gcc" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gcc")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gcc")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/gcc_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/gcov")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gcov" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gcov")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gcov")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/gcov_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/git")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/git_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/git-cvsserver")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-cvsserver" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-cvsserver")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-cvsserver")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/git-cvsserver_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/git-receive-pack")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-receive-pack" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-receive-pack")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-receive-pack")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/git-receive-pack_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/git-shell")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-shell" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-shell")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-shell")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/git-shell_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/git-upload-archive")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-upload-archive" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-upload-archive")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-upload-archive")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/git-upload-archive_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/git-upload-pack")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-upload-pack" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-upload-pack")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/git-upload-pack")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/git-upload-pack_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/gm4")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gm4" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gm4")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gm4")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/gm4_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/gnumake")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gnumake" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gnumake")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gnumake")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/gnumake_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/gperf")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gperf" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gperf")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/gperf")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/gperf_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/hdxml2manxml")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/hdxml2manxml" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/hdxml2manxml")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/hdxml2manxml")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/hdxml2manxml_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/headerdoc2html")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/headerdoc2html" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/headerdoc2html")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/headerdoc2html")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/headerdoc2html_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/indent")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/indent" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/indent")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/indent")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/indent_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/install_name_tool")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/install_name_tool" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/install_name_tool")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/install_name_tool")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/install_name_tool_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ld")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ld" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ld")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ld")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ld_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/lex")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lex" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lex")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lex")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/lex_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/libtool")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/libtool" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/libtool")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/libtool")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/libtool_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/lipo")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lipo" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lipo")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lipo")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/lipo_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/lldb")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lldb" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lldb")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lldb")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/lldb_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/llvm-g++")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/llvm-g++" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/llvm-g++")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/llvm-g++")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/llvm-g++_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/llvm-gcc")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/llvm-gcc" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/llvm-gcc")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/llvm-gcc")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/llvm-gcc_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/lorder")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lorder" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lorder")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/lorder")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/lorder_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/m4")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/m4" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/m4")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/m4")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/m4_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/make")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/make" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/make")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/make")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/make_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/mig")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mig" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mig")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mig")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/mig_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/mkdep")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mkdep" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mkdep")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/mkdep")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/mkdep_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/nasm")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nasm" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nasm")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nasm")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/nasm_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ndisasm")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ndisasm" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ndisasm")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ndisasm")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ndisasm_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/nm")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nm" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nm")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nm")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/nm_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/nmedit")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nmedit" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nmedit")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/nmedit")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/nmedit_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/objdump")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/objdump" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/objdump")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/objdump")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/objdump_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/otool")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/otool" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/otool")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/otool")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/otool_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/pagestuff")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/pagestuff" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/pagestuff")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/pagestuff")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/pagestuff_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ranlib")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ranlib" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ranlib")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ranlib")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ranlib_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/rebase")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/rebase" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/rebase")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/rebase")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/rebase_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/redo_prebinding")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/redo_prebinding" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/redo_prebinding")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/redo_prebinding")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/redo_prebinding_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/resolveLinks")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/resolveLinks" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/resolveLinks")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/resolveLinks")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/resolveLinks_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/rpcgen")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/rpcgen" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/rpcgen")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/rpcgen")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/rpcgen_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/segedit")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/segedit" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/segedit")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/segedit")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/segedit_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/size")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/size" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/size")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/size")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/size_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/strings")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/strings" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/strings")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/strings")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/strings_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/strip")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/strip" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/strip")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/strip")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/strip_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/svn")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svn" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svn")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svn")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/svn_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/svnadmin")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnadmin" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnadmin")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnadmin")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/svnadmin_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/svndumpfilter")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svndumpfilter" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svndumpfilter")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svndumpfilter")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/svndumpfilter_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/svnlook")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnlook" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnlook")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnlook")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/svnlook_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/svnserve")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnserve" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnserve")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnserve")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/svnserve_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/svnsync")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnsync" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnsync")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnsync")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/svnsync_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/svnversion")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnversion" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnversion")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/svnversion")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/svnversion_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/swift")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/swift" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/swift")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/swift")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/swift_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/swiftc")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/swiftc" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/swiftc")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/swiftc")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/swiftc_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/unifdef")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/unifdef" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/unifdef")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/unifdef")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/unifdef_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/unifdefall")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/unifdefall" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/unifdefall")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/unifdefall")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/unifdefall_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/xml2man")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xml2man" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xml2man")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xml2man")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/xml2man_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/yacc")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/yacc" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/yacc")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/yacc")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/yacc_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/agvtool")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/agvtool" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/agvtool")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/agvtool")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/agvtool_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/desdp")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/desdp" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/desdp")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/desdp")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/desdp_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/genstrings")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/genstrings" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/genstrings")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/genstrings")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/genstrings_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ibtool")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ibtool" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ibtool")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ibtool")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ibtool_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/ictool")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ictool" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ictool")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/ictool")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/ictool_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/instruments")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/instruments" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/instruments")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/instruments")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/instruments_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/iprofiler")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/iprofiler" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/iprofiler")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/iprofiler")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/iprofiler_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/opendiff")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/opendiff" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/opendiff")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/opendiff")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/opendiff_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/sdef")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/sdef" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/sdef")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/sdef")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/sdef_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/sdp")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/sdp" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/sdp")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/sdp")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/sdp_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/xcodebuild")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcodebuild" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcodebuild")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcodebuild")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/xcodebuild_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/xcscontrol")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcscontrol" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcscontrol")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcscontrol")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/xcscontrol_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/xcsdiagnose")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcsdiagnose" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcsdiagnose")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xcsdiagnose")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/xcsdiagnose_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  file(INSTALL DESTINATION "${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin" TYPE EXECUTABLE FILES "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/xed")
  if(EXISTS "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xed" AND
     NOT IS_SYMLINK "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xed")
    if(CMAKE_INSTALL_DO_STRIP)
      execute_process(COMMAND "/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/llvm-strip" "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling/usr/bin/xed")
    endif()
  endif()
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
  include("/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/CMakeFiles/xed_shim.dir/install-cxx-module-bmi-Release.cmake" OPTIONAL)
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/usr/bin")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "clang" "${_symlink_dir}/cc"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/cc: ${_symlink_result}")
        endif()
    
endif()

if(CMAKE_INSTALL_COMPONENT STREQUAL "cli" OR NOT CMAKE_INSTALL_COMPONENT)
          set(_symlink_dir "$ENV{DESTDIR}/usr/libexec/darling/usr/bin")
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E make_directory "${_symlink_dir}"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot create symlink directory ${_symlink_dir}: ${_symlink_result}")
        endif()
        execute_process(
            COMMAND "/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake" -E create_symlink "clang++" "${_symlink_dir}/c++"
            RESULT_VARIABLE _symlink_result)
        if(NOT _symlink_result STREQUAL "0")
            message(FATAL_ERROR "Cannot install symlink ${_symlink_dir}/c++: ${_symlink_result}")
        endif()
    
endif()

string(REPLACE ";" "\n" CMAKE_INSTALL_MANIFEST_CONTENT
       "${CMAKE_INSTALL_MANIFEST_FILES}")
if(CMAKE_INSTALL_LOCAL_ONLY)
  file(WRITE "/workspace/scratch/77906fa79d60/normal-cli-build/src/xcselect/install_local_manifest.txt"
     "${CMAKE_INSTALL_MANIFEST_CONTENT}")
endif()
