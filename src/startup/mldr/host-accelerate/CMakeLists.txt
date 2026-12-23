# SPDX-License-Identifier: GPL-3.0-or-later
# Standalone host build is also used by the qualification workflow.
add_library(darling-accelerate-elf SHARED backend.cpp)
set_target_properties(darling-accelerate-elf PROPERTIES
    OUTPUT_NAME darling-accelerate CXX_STANDARD 17 CXX_STANDARD_REQUIRED YES
    CXX_VISIBILITY_PRESET hidden VISIBILITY_INLINES_HIDDEN YES)
target_compile_options(darling-accelerate-elf PRIVATE -O2 -pthread -ffp-contract=off)
target_link_options(darling-accelerate-elf PRIVATE -pthread -Wl,--no-undefined)
target_link_libraries(darling-accelerate-elf PRIVATE ${CMAKE_DL_LIBS})
# Native ELF adapters are mapped by the Linux loader, not guest executable
# entry points. Author the same read-only-for-nonowners data mode explicitly.
# Standalone backend qualification builds do not generate guest catalogs.
if(COMMAND darling_declare_guest_metadata)
    darling_declare_guest_metadata(PATH lib/libdarling-accelerate.so TYPE file
        UID 0 GID 0 MODE 0644 COMPONENT core_native)
endif()
install(TARGETS darling-accelerate-elf LIBRARY DESTINATION libexec/darling/lib
    PERMISSIONS OWNER_READ OWNER_WRITE GROUP_READ WORLD_READ
    COMPONENT core_native)
