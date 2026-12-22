#!/bin/bash
# Native benchmark toolchain/runtime identity, not a guest image receipt.
set -euo pipefail
{
    uname -m
    cat /etc/os-release
    /usr/bin/c++ --version
    sha256sum "$(readlink -f /usr/bin/c++)"
    dpkg-query -W libc6 libstdc++6 libgcc-s1 g++
} | sha256sum | cut -d' ' -f1
