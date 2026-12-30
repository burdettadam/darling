# SPDX-License-Identifier: GPL-3.0-or-later
cmake_minimum_required(VERSION 3.16)
project(ordinary_sudo_image NONE)
list(PREPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_LIST_DIR}/../../../../cmake")
include(darling_runtime_file_metadata)

# Standalone metadata only. Never select the privileged package provider.
darling_declare_guest_metadata(PATH usr/bin/sudo TYPE file UID 0 GID 0 MODE 0755 COMPONENT cli)
darling_declare_sudo_documentation()
darling_declare_sudo_runtime_metadata()
darling_declare_sudo_policy_metadata()
darling_install_guest_metadata_declarations()
