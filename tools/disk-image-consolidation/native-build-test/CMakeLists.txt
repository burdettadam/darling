# SPDX-License-Identifier: GPL-3.0-or-later
cmake_minimum_required(VERSION 3.14)
project(dmg-host-isolation LANGUAGES CXX)

# Use the production native target, then reproduce the parent's later switch
# to guest-only definitions and compiler flags. A target declared directly in
# this parent would see those changes at generation time.
add_subdirectory("${CMAKE_CURRENT_LIST_DIR}/../../../src/disk-image-probe" host)
add_definitions(-D__APPLE__ -D__MACH__ -DDARWIN)
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -target x86_64-apple-darwin20")
