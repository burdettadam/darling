cmake_minimum_required(VERSION 3.14)
project(ownership_lower NONE)
include("${CMAKE_CURRENT_LIST_DIR}/../../../../cmake/darling_guest_metadata.cmake")

# Only the inert copy-up inputs. Never install this partial catalog.
set(root opt/darling-ownership-contracts)
darling_declare_guest_metadata(PATH ${root} TYPE directory
    UID 0 GID 0 MODE 0755 COMPONENT ownership)
darling_declare_guest_metadata(PATH ${root}/links TYPE directory
    UID 0 GID 0 MODE 0777 COMPONENT ownership)
foreach(name lower links/source links/alias)
    darling_declare_guest_metadata(PATH ${root}/${name} TYPE file
        UID 0 GID 0 MODE 0666 COMPONENT ownership)
endforeach()
darling_install_guest_metadata_declarations()
