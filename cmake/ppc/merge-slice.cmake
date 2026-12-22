# Copyright (C) 2026 Lubos Dolezel
#
# cmake -DLIPO=<lipo> -DFAT=<file> -DPPC=<thin ppc file> [-DUSE_REPLACE=ON] -P merge-slice.cmake
#
# Makes FAT hold PPC as its ppc slice, next to the slices it already has: an older ppc slice is
# dropped first, so that running the step again is harmless. USE_REPLACE is an explicit
# candidate path for tools such as LLVM lipo that implement -replace but not -remove.

cmake_minimum_required(VERSION 3.13)

foreach (var LIPO FAT PPC)
	if (NOT ${var})
		message(FATAL_ERROR "merge-slice: ${var} is not set")
	endif ()
endforeach ()

execute_process(COMMAND "${LIPO}" -archs "${FAT}"
	OUTPUT_VARIABLE archs OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE rc ERROR_VARIABLE err)
if (rc)
	message(FATAL_ERROR "merge-slice: ${LIPO} -archs ${FAT} failed: ${err}")
endif ()
separate_arguments(archs)

if (USE_REPLACE)
	execute_process(COMMAND "${LIPO}" -archs "${PPC}"
		OUTPUT_VARIABLE ppc_arch OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE rc ERROR_VARIABLE err)
	if (rc OR NOT ppc_arch STREQUAL "ppc")
		message(FATAL_ERROR "merge-slice: PPC must contain exactly one PowerPC slice: ${err}")
	endif ()
endif ()

set(work "${FAT}.ppc-merge.tmp")
if ("ppc" IN_LIST archs)
	list(LENGTH archs count)
	if (count EQUAL 1)
		# Only the ppc slice is left: nothing to keep.
		file(REMOVE "${work}")
		execute_process(COMMAND "${CMAKE_COMMAND}" -E copy "${PPC}" "${work}" RESULT_VARIABLE rc)
	elseif (USE_REPLACE)
		# LLVM documents -replace in its public command guide. It consumes
		# a universal input and a thin replacement, leaving other slices intact.
		execute_process(COMMAND "${LIPO}" "${FAT}" -replace ppc "${PPC}" -output "${work}" RESULT_VARIABLE rc ERROR_VARIABLE err)
	else ()
		execute_process(COMMAND "${LIPO}" "${FAT}" -remove ppc -output "${work}.thin" RESULT_VARIABLE rc ERROR_VARIABLE err)
		if (rc)
			message(FATAL_ERROR "merge-slice: removing the old ppc slice failed: ${err}")
		endif ()
		execute_process(COMMAND "${LIPO}" -create "${work}.thin" "${PPC}" -output "${work}" RESULT_VARIABLE rc ERROR_VARIABLE err)
		file(REMOVE "${work}.thin")
	endif ()
else ()
	execute_process(COMMAND "${LIPO}" -create "${FAT}" "${PPC}" -output "${work}" RESULT_VARIABLE rc ERROR_VARIABLE err)
endif ()
if (rc)
	file(REMOVE "${work}")
	message(FATAL_ERROR "merge-slice: lipo failed: ${err}")
endif ()
file(RENAME "${work}" "${FAT}")
