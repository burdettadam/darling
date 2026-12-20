cmake_minimum_required(VERSION 3.14)
project(ordinary_stat_inputs NONE)
list(INSERT CMAKE_MODULE_PATH 0 "${CMAKE_CURRENT_LIST_DIR}/../../../../cmake")
include(darling_runtime_file_metadata)

# Isolated test inventory only. Never installed into a running prefix.
darling_declare_guest_metadata(PATH data TYPE directory UID 60010 GID 60020 MODE 0755 COMPONENT ownership)
foreach(name IN ITEMS source alias)
    darling_declare_guest_metadata(PATH data/${name} TYPE file UID 60010 GID 60020 MODE 0644 COMPONENT ownership)
endforeach()
darling_declare_sudoers_file(ownership data/sudoers)
darling_install_guest_metadata_declarations()
