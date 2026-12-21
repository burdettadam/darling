# Included only for the hosted Ninja concurrency experiment.
# Dependencies may set the GLOBAL JOB_POOLS property during configuration,
# overriding CMAKE_JOB_POOLS. Register our pool after all subdirectories.
function(burdettie_ci_register_link_pool)
    if(NOT BURDETTIE_CI_LINK_JOBS MATCHES "^[1-9][0-9]*$")
        message(FATAL_ERROR "Invalid CI link pool size")
    endif()
    get_property(pools GLOBAL PROPERTY JOB_POOLS)
    foreach(pool IN LISTS pools)
        if(pool MATCHES "^ci_link=")
            if(NOT pool STREQUAL "ci_link=${BURDETTIE_CI_LINK_JOBS}")
                message(FATAL_ERROR "Conflicting ci_link pool: ${pool}")
            endif()
            return()
        endif()
    endforeach()
    set_property(GLOBAL APPEND PROPERTY JOB_POOLS "ci_link=${BURDETTIE_CI_LINK_JOBS}")
endfunction()
cmake_language(DEFER CALL burdettie_ci_register_link_pool)
