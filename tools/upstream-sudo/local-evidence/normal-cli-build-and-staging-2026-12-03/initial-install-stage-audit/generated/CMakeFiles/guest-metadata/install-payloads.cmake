if(CMAKE_INSTALL_COMPONENT)
    return()
endif()
execute_process(COMMAND "/usr/bin/python3.13" -I "/workspace/scratch/77906fa79d60/normal-cli-source/cmake/guest-metadata-payloads.py"
    --lower "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling"
    --catalog-directory "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/share/darling/guest-metadata"
    --declarations "6416ea62e51117e81609ee58d71ad176d7e1a0bace2b8f4445ee6cbc0cbfbcc7"
    RESULT_VARIABLE _darling_payload_result)
if(NOT "${_darling_payload_result}" STREQUAL "0")
    message(FATAL_ERROR "Guest metadata payloads: installed payload recording failed (${_darling_payload_result})")
endif()
list(APPEND CMAKE_INSTALL_MANIFEST_FILES "${CMAKE_INSTALL_PREFIX}/share/darling/guest-metadata/payloads.manifest")
unset(_darling_payload_result)
