cmake_minimum_required(VERSION 3.13)
project(upstream_sudo_recipe NONE)

# Standalone and opt-in: this does not change Darling's normal build graph.
enable_testing()
find_package(Python3 REQUIRED COMPONENTS Interpreter)
find_package(Git REQUIRED)
find_program(SH_EXECUTABLE sh)
if(NOT SH_EXECUTABLE)
	message(FATAL_ERROR "A POSIX shell is required")
endif()

add_test(NAME upstream_sudo_manifest
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/manifest.py)
add_test(NAME upstream_sudo_contract_runner
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/contract-runner.py
		${CMAKE_COMMAND} ${CMAKE_CTEST_COMMAND})
set_tests_properties(upstream_sudo_contract_runner PROPERTIES TIMEOUT 30)
add_test(NAME upstream_sudo_acceptance_ledger
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/acceptance.py)
add_test(NAME upstream_sudo_policy_runner
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/policy/test-runner.py
		${CMAKE_COMMAND} ${CMAKE_CTEST_COMMAND})
add_test(NAME upstream_sudo_delivery
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/delivery.py)
add_test(NAME upstream_sudo_production_pam
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/pam-policy.py)
add_test(NAME upstream_sudo_package_producer
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/package-producer.py ${CMAKE_COMMAND})
add_test(NAME upstream_sudo_package_artifacts
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/package-artifacts.py)
add_test(NAME upstream_sudo_package_baseline
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/package-baseline.py)
set_tests_properties(upstream_sudo_package_baseline PROPERTIES TIMEOUT 120)
add_test(NAME upstream_sudo_package_isolation
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/package-isolation/tests.py)
set_tests_properties(upstream_sudo_package_isolation PROPERTIES TIMEOUT 60)
add_test(NAME upstream_sudo_package_lifecycle
	COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_CURRENT_SOURCE_DIR}/tests/package-lifecycle.py)
set_tests_properties(upstream_sudo_package_lifecycle PROPERTIES TIMEOUT 60)
add_test(NAME upstream_sudo_account_contracts
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/account-contracts/tests.py
		${CMAKE_COMMAND} ${CMAKE_CTEST_COMMAND})
add_test(NAME upstream_sudo_delivery_transaction
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/delivery-transaction.py
		${CMAKE_COMMAND} ${CMAKE_CTEST_COMMAND})
add_test(NAME upstream_sudo_delivery_runtime
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/delivery-runtime.py
		${CMAKE_COMMAND} ${CMAKE_CTEST_COMMAND})
add_test(NAME upstream_sudo_pam_runner
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/pam-contracts/tests.py
		--suite-tools ${CMAKE_COMMAND} ${CMAKE_CTEST_COMMAND})
add_test(NAME upstream_sudo_od_account_backend COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/pam-contracts/test-backend.py)
foreach(stage initialization conversation authentication account credentials session entry inputs)
	add_test(NAME upstream_sudo_pam_control_${stage}
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/pam-contracts/tests.py --stage ${stage})
	set_tests_properties(upstream_sudo_pam_control_${stage} PROPERTIES LABELS "pam;host-control" TIMEOUT 30)
endforeach()
add_test(NAME upstream_sudo_pam_accounts
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/pam-contracts/test-account.py)
add_test(NAME upstream_sudo_pam_install
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/pam-contracts/test-install.py)
add_test(NAME upstream_sudo_pam_inputs
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/pam-contracts/test-inputs.py)
add_test(NAME upstream_sudo_authenticated_policy
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/sudo-authentication/test-policy.py)
add_test(NAME upstream_sudo_authentication
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/sudo-authentication/tests.py)
add_test(NAME upstream_sudo_command_runner
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/command-contracts/tests.py)
add_test(NAME upstream_sudo_credential_completion
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/credential-completion/tests.py)
add_test(NAME upstream_sudo_credential_boundaries
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/credential-boundaries/tests.py)
add_test(NAME upstream_sudo_ownership_observations
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/ownership-observations.py)
add_test(NAME upstream_sudo_direct_runner
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/direct-runner.py)
add_test(NAME upstream_sudo_ownership_persistence
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/ownership-persistence/tests.py)
add_test(NAME upstream_sudo_lifecycle
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/lifecycle/tests.py)
add_test(NAME upstream_sudo_saved_id_review
	COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/credential-pairs/test-review.py)
add_test(NAME upstream_sudo_saved_id_decision
	COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_CURRENT_SOURCE_DIR}/credential-saved-ids/test-decision.py)
add_test(NAME upstream_sudo_saved_id_fixture
	COMMAND ${Python3_EXECUTABLE} -I ${CMAKE_CURRENT_SOURCE_DIR}/credential-saved-ids/tests.py
		${CMAKE_COMMAND} ${CMAKE_CTEST_COMMAND})
# On a clean runner CTest has no previous durations. Start the deadline
# fixture early so its waits overlap the archive and manifest suites.
set_tests_properties(upstream_sudo_saved_id_fixture PROPERTIES COST 12)
set_tests_properties(upstream_sudo_package_producer upstream_sudo_package_artifacts
	upstream_sudo_manifest upstream_sudo_package_lifecycle PROPERTIES COST 8)
set_tests_properties(upstream_sudo_acceptance_ledger upstream_sudo_policy_runner
	upstream_sudo_delivery upstream_sudo_production_pam upstream_sudo_package_producer
	upstream_sudo_package_artifacts upstream_sudo_account_contracts
	upstream_sudo_delivery_transaction upstream_sudo_delivery_runtime upstream_sudo_pam_runner
	upstream_sudo_pam_accounts upstream_sudo_pam_install upstream_sudo_authenticated_policy
	upstream_sudo_pam_inputs upstream_sudo_authentication
	upstream_sudo_command_runner upstream_sudo_credential_completion upstream_sudo_credential_boundaries
	upstream_sudo_direct_runner upstream_sudo_ownership_persistence upstream_sudo_ownership_observations
	upstream_sudo_saved_id_review upstream_sudo_saved_id_decision upstream_sudo_saved_id_fixture
	upstream_sudo_lifecycle PROPERTIES TIMEOUT 60)
foreach(script darling-clang configure-sudo.sh build-and-stage.sh prepare-libressl-prefix.sh)
	add_test(NAME upstream_sudo_syntax_${script}
		COMMAND ${SH_EXECUTABLE} -n ${CMAKE_CURRENT_SOURCE_DIR}/${script})
endforeach()

option(UPSTREAM_SUDO_BUILD_TEST "Build and stage sudo against a prepared Darling installation" OFF)
set(SUDO_LAYOUT "isolated" CACHE STRING "Upstream sudo installation layout")
set_property(CACHE SUDO_LAYOUT PROPERTY STRINGS isolated system)
if(NOT SUDO_LAYOUT STREQUAL "isolated" AND NOT SUDO_LAYOUT STREQUAL "system")
	message(FATAL_ERROR "SUDO_LAYOUT must be isolated or system")
endif()
if(UPSTREAM_SUDO_BUILD_TEST)
	set(sudo_cache_request false)
	if("$ENV{CI_FULL_SUDO_CACHE_REQUEST}" STREQUAL "true")
		set(sudo_cache_request true)
	endif()
	foreach(input DARLING_SRC DARLING_PREFIX SUDO_SRC INPUT_MANIFEST SIGNER)
		set(${input} "" CACHE PATH "Explicit input for the upstream sudo recipe")
		if(NOT IS_ABSOLUTE "${${input}}" OR NOT EXISTS "${${input}}")
			message(FATAL_ERROR "Set ${input} to an existing absolute path")
		endif()
	endforeach()
	set(SUDO_BUILD_DIR "${CMAKE_CURRENT_BINARY_DIR}/sudo-build" CACHE PATH "New sudo build directory")
	set(SUDO_STAGE_DIR "${CMAKE_CURRENT_BINARY_DIR}/sudo-stage" CACHE PATH "New sudo staging directory")
	add_test(NAME upstream_sudo_inputs
		COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/manifest.py verify
			--darling-source ${DARLING_SRC} --sudo-source ${SUDO_SRC}
			--prefix ${DARLING_PREFIX} --manifest ${INPUT_MANIFEST})
	set_tests_properties(upstream_sudo_inputs PROPERTIES FIXTURES_SETUP upstream_sudo_inputs)
	add_test(NAME upstream_sudo_build
		COMMAND ${CMAKE_COMMAND} -E env
			"DARLING_SRC=${DARLING_SRC}" "DARLING_PREFIX=${DARLING_PREFIX}"
			"SUDO_SRC=${SUDO_SRC}" "INPUT_MANIFEST=${INPUT_MANIFEST}"
			"SIGNER=${SIGNER}" "BUILD_DIR=${SUDO_BUILD_DIR}" "STAGE_DIR=${SUDO_STAGE_DIR}"
			"SUDO_LAYOUT=${SUDO_LAYOUT}"
			"CI_FULL_SUDO_CACHE=${sudo_cache_request}"
			${SH_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/build-and-stage.sh)
	set_tests_properties(upstream_sudo_build PROPERTIES
		# The build launches its own parallel Make and writes the live stage.
		FIXTURES_REQUIRED upstream_sudo_inputs RUN_SERIAL TRUE TIMEOUT 1800)
endif()
