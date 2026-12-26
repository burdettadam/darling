#!/bin/bash
set -euo pipefail
server=src/external/darlingserver
c++ -std=c++17 -O1 -Wall -Wextra -Werror -pthread -ffunction-sections -fdata-sections \
    -I"$server/internal-include" -I"$server/include" tools/upstream-sudo/native-ownership/{cli-startup,cli-startup-main}.cpp \
    "$server"/src/{startup-composefs-coordinator,startup-composefs-generation,filesystem-authority,filesystem-path-context,filesystem-path-resolver,filesystem-records,startup-filesystem,startup-directories,image-generation,guest-metadata,protected-installation,filesystem-object,readable-object,utility}.cpp \
    -Wl,--gc-sections -lcrypto -lmount -o "${1:?output required}"
