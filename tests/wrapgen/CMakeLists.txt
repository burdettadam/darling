# Host-only qualification without the Darling SDK or any submodule checkout.
cmake_minimum_required(VERSION 3.13)
project(wrapgen_qualification C CXX)

enable_testing()
add_subdirectory(../../src/libelfloader/wrapgen wrapgen)
