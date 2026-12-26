// SPDX-License-Identifier: GPL-3.0-or-later
#include "cli-startup.hpp"

int main(int argc, char** argv) {
    return CliStartupCheck::verifyStaged(argc, argv);
}
