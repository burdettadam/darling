# Stand-alone host inspector for packages assembled from prebuilt trees.
cmake_minimum_required(VERSION 3.16)
project(DarlingPackageInspector LANGUAGES C CXX)
include("${CMAKE_CURRENT_LIST_DIR}/../llvm-inspect.cmake")
