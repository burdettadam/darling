cmake_minimum_required(VERSION 3.14)
project(ordinary_stat_inputs NONE)
include("${CMAKE_CURRENT_LIST_DIR}/../../../../cmake/darling_guest_metadata.cmake")

# Isolated test inventory only. Never installed into a running prefix.
darling_declare_guest_metadata(PATH data TYPE directory UID 60010 GID 60020 MODE 0755 COMPONENT ownership)
foreach(name IN ITEMS source alias)
    darling_declare_guest_metadata(PATH data/${name} TYPE file UID 60010 GID 60020 MODE 0644 COMPONENT ownership)
endforeach()
darling_declare_guest_metadata(PATH data/sudoers TYPE file UID 0 GID 0 MODE 0440 COMPONENT ownership)
darling_install_guest_metadata_declarations()
