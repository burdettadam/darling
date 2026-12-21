# CMake generated Testfile for 
# Source directory: /workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/source
# Build directory: /workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/build
# 
# This file includes the relevant testing commands required for 
# testing this directory and lists subdirectories to be tested as well.
add_test(installed_library_metadata "/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake" "-E" "env" "CMAKE=/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake" "/usr/bin/python3.13" "-I" "-B" "/workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/source/tests/installed-library-metadata.py")
set_tests_properties(installed_library_metadata PROPERTIES  FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED" TIMEOUT "60" _CMAKE_TEST_BUILD_DEPENDS "" _BACKTRACE_TRIPLES "/workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/source/CMakeLists.txt;5;add_test;/workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/source/CMakeLists.txt;0;")
add_test(framework_install_ownership "/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake" "-E" "env" "CMAKE=/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake" "/usr/bin/python3.13" "-I" "-B" "/workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/source/tests/framework-install-ownership.py")
set_tests_properties(framework_install_ownership PROPERTIES  FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED" TIMEOUT "60" _CMAKE_TEST_BUILD_DEPENDS "" _BACKTRACE_TRIPLES "/workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/source/CMakeLists.txt;9;add_test;/workspace/scratch/77906fa79d60/third-batch-registration-evidence/cmake-enumeration/source/CMakeLists.txt;0;")
