# CMake generated Testfile for 
# Source directory: /workspace/scratch/77906fa79d60/normal-cli-staging-registration/source
# Build directory: /workspace/scratch/77906fa79d60/normal-cli-staging-registration/build
# 
# This file includes the relevant testing commands required for 
# testing this directory and lists subdirectories to be tested as well.
add_test(setcap_installation_staging "/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake" "-E" "env" "CMAKE=/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake" "/usr/bin/python3.13" "-I" "-B" "/workspace/scratch/77906fa79d60/normal-cli-staging-registration/source/tests/setcap-install.py")
set_tests_properties(setcap_installation_staging PROPERTIES  FAIL_REGULAR_EXPRESSION "FAIL|BLOCKED" TIMEOUT "60" _CMAKE_TEST_BUILD_DEPENDS "" _BACKTRACE_TRIPLES "/workspace/scratch/77906fa79d60/normal-cli-staging-registration/source/CMakeLists.txt;5;add_test;/workspace/scratch/77906fa79d60/normal-cli-staging-registration/source/CMakeLists.txt;0;")
