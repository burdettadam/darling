# Development-only comparison of the measured top compiler CPU consumer.
# Do not change the full qualification build or other targets' flags.
function(burdettie_ci_tune_icu)
    if(NOT BURDETTIE_CI_ICU_OPT MATCHES "^[12]$")
        message(FATAL_ERROR "Invalid ICU optimization experiment")
    endif()
    if(NOT TARGET icucore)
        message(FATAL_ERROR "Expected configured icucore target is absent")
    endif()
    target_compile_options(icucore PRIVATE
        "$<$<COMPILE_LANGUAGE:C,CXX>:-O${BURDETTIE_CI_ICU_OPT}>")
endfunction()
cmake_language(DEFER CALL burdettie_ci_tune_icu)
