# SPDX-License-Identifier: GPL-3.0-or-later
# Standalone host build is also used by the qualification workflow.
add_library(darling-accelerate-elf SHARED backend.cpp)
set_target_properties(darling-accelerate-elf PROPERTIES
    OUTPUT_NAME darling-accelerate CXX_STANDARD 17 CXX_STANDARD_REQUIRED YES
    CXX_VISIBILITY_PRESET hidden VISIBILITY_INLINES_HIDDEN YES)
target_compile_options(darling-accelerate-elf PRIVATE -O2 -pthread -ffp-contract=off)
target_link_options(darling-accelerate-elf PRIVATE -pthread -Wl,--no-undefined)
target_link_libraries(darling-accelerate-elf PRIVATE ${CMAKE_DL_LIBS})
install(TARGETS darling-accelerate-elf DESTINATION libexec/darling/lib COMPONENT core_native)
