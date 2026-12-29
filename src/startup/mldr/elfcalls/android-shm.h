// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

int mldr_shm_open(const char* name, int flags, unsigned short mode);
int mldr_shm_unlink(const char* name);
