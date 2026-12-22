# Opt-in complete-object-list static archive rule. LLVM libtool partitions
# universal Mach-O inputs into indexed Darwin archives by architecture itself.
# This is not a global CMAKE_AR/CMAKE_RANLIB or incremental ar API replacement.
# Keep external consumers and large/response-file rules on the retained backend
# until tested. Set only in a directory whose static library rules are qualified.
function(darling_use_llvm_libtool_archives libtool)
    if (NOT IS_ABSOLUTE "${libtool}" OR NOT EXISTS "${libtool}")
        message(FATAL_ERROR "Select an existing absolute llvm-libtool-darwin path")
    endif()
    foreach(lang C CXX ASM OBJC OBJCXX)
        set(CMAKE_${lang}_CREATE_STATIC_LIBRARY
            "\"${libtool}\" -static -D <LINK_FLAGS> -o <TARGET> <OBJECTS>"
            PARENT_SCOPE)
    endforeach()
endfunction()
