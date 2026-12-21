/*
This file is part of Darling.

Copyright (C) 2026 Darling Developers

Darling is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

Darling is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with Darling.  If not, see <http://www.gnu.org/licenses/>.
*/

#include <stdio.h>
#include <stdlib.h>
#include "interpreter_path.h"

void vchroot_unexpand_interpreter(struct load_results* lr) {
	static char unexpanded[4096];

	if (lr->root_path) {
		if (!mldr_unexpand_path(lr, lr->argv[0], unexpanded, sizeof(unexpanded))) {
			fprintf(stderr, "Interpreter path is too long (limit %zu bytes)\n", sizeof(unexpanded) - 1);
			exit(1);
		}

		lr->argv[0] = unexpanded;
	}
}
