cmake_minimum_required(VERSION 3.14)
project(darling_host_llvm_qualification C CXX)
set(APPLE_TARGET_TRIPLET_PRIMARY x86_64-apple-darwin)
set(APPLE_ARCH_PRIMARY x86_64)
set(DARLING_LLVM_HOST_COMMANDS ON)
set(DARLING_QUALIFY_CCTOOLS_DIR "${CMAKE_CURRENT_LIST_DIR}/../../src/external/cctools-port" CACHE PATH "Pinned cctools-port source")
# Same retained archive and linker targets as the macOS cross-build, and the
# same production LLVM misc adapters. Thin archive adapters are test-only.
add_subdirectory("${DARLING_QUALIFY_CCTOOLS_DIR}/cctools/ld64/src" ld64)
add_subdirectory("${DARLING_QUALIFY_CCTOOLS_DIR}/cctools/ar" ar)
add_subdirectory("${DARLING_QUALIFY_CCTOOLS_DIR}/cctools/misc" misc)
include("${CMAKE_CURRENT_LIST_DIR}/../../cmake/darling_host_llvm.cmake")
darling_add_llvm_host_commands("${CMAKE_BINARY_DIR}/llvm-thin-ar" "${CMAKE_BINARY_DIR}/misc" THIN_ARCHIVES)
# Compile the production buildtools directory, including its inherited cctools
# header search paths and project setup, rather than only the inspector module.
add_subdirectory("${CMAKE_CURRENT_LIST_DIR}/../../src/buildtools" buildtools)
foreach(tool getuuid elfdep)
    target_include_directories(${tool} PRIVATE "${DARLING_QUALIFY_CCTOOLS_DIR}/cctools/include")
    target_compile_definitions(${tool} PRIVATE DARLING)
    set_target_properties(${tool} PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
endforeach()
