include(FindSetcap)

function(setcap file caps)
	# Packaging stages carry files, not native capability activation. Keep this
	# decision at install time: DESTDIR need not be set during configuration.
	# Quote the configured command and arguments as literals in the generated
	# script, including paths containing spaces, quotes, dollars or semicolons.
	set(_setcap_command "${SETCAP_EXECUTABLE}")
	set(_setcap_caps "${caps}")
	set(_setcap_target "/${CMAKE_INSTALL_PREFIX}/${file}")
	foreach(_setcap_argument _setcap_command _setcap_caps _setcap_target)
		string(REPLACE "\\" "\\\\" ${_setcap_argument} "${${_setcap_argument}}")
		string(REPLACE "\"" "\\\"" ${_setcap_argument} "${${_setcap_argument}}")
		string(REPLACE "$" "\\$" ${_setcap_argument} "${${_setcap_argument}}")
	endforeach()
	install(CODE "if(\"\$ENV{DESTDIR}\" STREQUAL \"\")
		execute_process(
			COMMAND \"${_setcap_command}\" \"${_setcap_caps}\" \"${_setcap_target}\"
			RESULT_VARIABLE _SETCAP_RESULT
		)
		if(_SETCAP_RESULT)
			message(WARNING \"setcap failed (\${_SETCAP_RESULT}).\")
		endif()
	endif()")

endfunction(setcap)

