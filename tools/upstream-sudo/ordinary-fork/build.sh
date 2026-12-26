#!/bin/bash
# A fresh ordinary CLI build. Do not use the selected Mach-O filesystem
# profile: its pre-fork refusal is a separate, required boundary.
set -euo pipefail
test "$RUNNER_ENVIRONMENT" = github-hosted
case "$MANAGED_EXEC_PROFILE" in
    fork) birth=OFF ;;
    birth) birth=ON ;;
    *) exit 64 ;;
esac
case "${DEFAULT_FORK:-false}" in
    false) fork_options=(-DDARLING_TEST_ORDINARY_FORK_OPERATIONS=ON) ;;
    true)
        [[ $MANAGED_EXEC_PROFILE == fork && $GITHUB_EVENT_NAME == workflow_dispatch ]]
        fork_options=() ;;
    *) exit 64 ;;
esac
test "$(id -u)" != 0
work="$RUNNER_TEMP/ordinary-fork"
mkdir -m700 "$work"
verify_source() {
    test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
    git diff --exit-code --ignore-submodules=untracked HEAD
    git submodule status --recursive >"$work/pins"
    if grep -v '^ ' "$work/pins"; then exit 1; fi
    for module in xnu darlingserver; do
        test "$(git -C src/external/$module rev-parse HEAD)" = "$(git rev-parse HEAD:src/external/$module)"
    done
}
verify_source
build="$work/build"
report_failure() {
    local rc=$?
    trap - EXIT
    if (( rc )); then
        python3 -I -B tools/upstream-sudo/ordinary-fork/failure.py "$work/build.log" ||
            echo "::error::Incomplete ordinary CLI build log transport"
    fi
    exit "$rc"
}
trap report_failure EXIT
# Fresh CMake defaults select stock (including GUI) and both Intel slices.
# Match the ordinary x86_64 CLI installation used in the guest control.
generator="${CORE_GENERATOR:-make}"
case "$generator" in
    make) cmake_generator='Unix Makefiles' ;;
    ninja) cmake_generator=Ninja ;;
    *) exit 64 ;;
esac
echo "Ordinary CLI generator: $cmake_generator"
entry_trace=OFF
attached_stat=OFF
if [[ ${INDEXED_COPY_UP:-false} == true ]]; then
    [[ $MANAGED_EXEC_PROFILE == fork && $GITHUB_EVENT_NAME == workflow_dispatch ]]
    attached_stat=ON
fi
if [[ $MANAGED_EXEC_PROFILE == fork ]]; then entry_trace=ON; fi
started=$SECONDS
cmake -S . -B "$build" -G "$cmake_generator" -DCMAKE_INSTALL_PREFIX=/usr -DCOMPONENTS=cli -DDARLING_ARCHS=x86_64 \
    -DSWIFT_TOOLCHAIN=OFF -DENABLE_METAL=OFF -DDARLING_GENERATE_CLI_IMAGE_DECLARATIONS=ON \
    "${fork_options[@]}" -DDARLING_TEST_FORK_BIRTH:BOOL="$birth" \
    -DDARLING_TEST_SHELLSPAWN_ENTRY:BOOL="$entry_trace" \
    -DDARLING_TEST_READONLY_STAT_PROBE:BOOL="$entry_trace" \
    -DDARLING_TEST_ATTACHED_STAT:BOOL="$attached_stat" \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DDARLING_NO_CCACHE=ON \
    -DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF >"$work/build.log" 2>&1
grep -Fx 'COMPONENTS:STRING=cli' "$build/CMakeCache.txt"
grep -Fx 'DARLING_ARCHS:STRING=x86_64' "$build/CMakeCache.txt"
if [[ ${DEFAULT_FORK:-false} == true ]]; then
    grep -Fx 'DARLING_TEST_ORDINARY_FORK_OPERATIONS:BOOL=OFF' "$build/CMakeCache.txt"
else
    grep -Fx 'DARLING_TEST_ORDINARY_FORK_OPERATIONS:BOOL=ON' "$build/CMakeCache.txt"
fi
grep -Fx "DARLING_TEST_FORK_BIRTH:BOOL=$birth" "$build/CMakeCache.txt"
grep -Fx 'DARLING_COMPOSEFS_INSTALLATION_ROOT:PATH=' "$build/CMakeCache.txt"
grep -Fx 'DARLING_TEST_PUBLIC_PATH_QUERIES:BOOL=OFF' "$build/CMakeCache.txt"
grep -Fx "DARLING_TEST_READONLY_STAT_PROBE:BOOL=$entry_trace" "$build/CMakeCache.txt"
grep -Fx "DARLING_TEST_ATTACHED_STAT:BOOL=$attached_stat" "$build/CMakeCache.txt"
grep -Fx 'DARLING_TEST_PATH_STAT_DISPATCH:BOOL=OFF' "$build/CMakeCache.txt"
grep -Fx 'DARLING_SUDO_PROVIDER:STRING=shim' "$build/CMakeCache.txt"
grep -Fx 'DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF' "$build/CMakeCache.txt"
printf 'Ordinary CLI configure seconds: %s\n' "$((SECONDS - started))"
started=$SECONDS
cmake --build "$build" --parallel 4 >>"$work/build.log" 2>&1
printf 'Ordinary CLI build seconds: %s\n' "$((SECONDS - started))"
started=$SECONDS
DESTDIR="$work/stage" cmake --install "$build" >>"$work/build.log" 2>&1
printf 'Ordinary CLI install seconds: %s\n' "$((SECONDS - started))"
if [[ $MANAGED_EXEC_PROFILE == fork ]]; then
    recipe="$PWD/tools/upstream-sudo"
    export DARLING_SRC="$PWD" DARLING_PREFIX="$work/stage/usr" SUDO_SRC="$RUNNER_TEMP/visudo-source"
    export INPUT_MANIFEST="$work/runtime-inputs.json" BUILD_DIR="$work/sudo-build" STAGE_DIR="$work/sudo-stage"
    export SUDO_LAYOUT=isolated SIGNER="$build/src/buildtools/adhoc-sign"
    python3 -I -B "$recipe/manifest.py" create --darling-source "$PWD" --sudo-source "$SUDO_SRC" \
        --prefix "$DARLING_PREFIX" --darling-commit "$GITHUB_SHA" \
        --sudo-commit d1b48c651cec19fe37d1f0d3299d2283fb0f88e4 >"$INPUT_MANIFEST"
    if [[ $attached_stat == ON ]]; then
        mkdir "$work/logs" "$work/results"
        sha256sum "$INPUT_MANIFEST" >"$work/results/runtime-inputs.sha256"
    fi
    "$recipe/build-and-stage.sh" >>"$work/build.log" 2>&1
    # Use the inspected upstream objects for each layout, outside its package.
    build_event() {
        local probe=$1 libdir=$2
        local -a objects=()
        case "$probe" in
            event-monitor) objects=("$work/installed-groups.o") ;;
            event-nopty) objects=("$BUILD_DIR/src/exec.o" "$BUILD_DIR/src/suspend_parent.o") ;;
            event-conversation|event-pam)
                objects=("$BUILD_DIR"/src/{conversation,tgetpass,env_hooks,hooks,limits}.o)
                if [[ $probe == event-pam ]]; then
                    objects+=(-DDARLING_TEST_PAM_REFUSAL -I"$SUDO_SRC/plugins/sudoers"
                        -I"$BUILD_DIR/plugins/sudoers" "$recipe/event-conversation.c"
                        "$BUILD_DIR/plugins/sudoers/.libs"/{sudo_auth,check,policy,sudoers_debug,timestamp}.o
                        "$BUILD_DIR/plugins/sudoers/.libs/libparsesudoers.a" -lpam)
                fi ;;
        esac
        "$recipe/darling-clang" -O1 -fvisibility=hidden -Wno-deprecated-declarations \
            -I"$SUDO_SRC/include" -I"$BUILD_DIR" -I"$BUILD_DIR/src" -I"$SUDO_SRC/src" \
            -I"$SUDO_SRC/lib/util" -I"$BUILD_DIR/libressl/include" -DZLIB_CONST -D_FORTIFY_SOURCE=2 \
            "$recipe/$probe.c" "${objects[@]}" -Wl,-dead_strip -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" \
            -L"$libdir" -lsudo_util -lutil -o "$work/$probe"
        "$SIGNER" "$work/$probe"
    }
    build_event event-pam "$STAGE_DIR/opt/sudo-upstream/libexec/sudo"
    # Upstream regression programs stay outside both installed packages.
    build_regression() (
        local program=$1 dest=$2 name=${1##*/}
        cd "$BUILD_DIR/${program%/*}"
        if [[ $name == check_starttime ]]; then
            # starttime.c defines this privately. Without it the upstream
            # regression compiles an empty main even on 4.4BSD platforms.
            grep -qx '#define HAVE_KINFO_PROC_44BSD 1' "$BUILD_DIR/config.h"
            make -j4 --eval='check_starttime.o: private CPPFLAGS += -Dsudo_kinfo_proc=kinfo_proc' "$name"
        else
            make -j4 "$name"
        fi
        /bin/sh "$BUILD_DIR/libtool" --mode=install /usr/bin/install -m 0755 "$name" "$dest/$name"
        "$SIGNER" "$dest/$name"
    )
    (
        for program in plugins/sudoers/testsudoers lib/util/getgids lib/util/closefrom_test lib/util/open_parent_dir_test plugins/sudoers/check_starttime src/check_ttyname; do
            build_regression "$program" "$work"
        done
        test -z "$(git -C "$SUDO_SRC" status --porcelain)"
    ) >>"$work/build.log" 2>&1
    "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
        "$DARLING_SRC/src/external/xnu/darling/tests/proc-info-listfds.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$work/proc-info-listfds"
    "$SIGNER" "$work/proc-info-listfds"
    # The credential consolidation moved the strict POSIX installed-group
    # reader into a shared translation unit. Build it once with the same
    # feature-test boundary as the standalone group probe and reuse it below.
    "$recipe/darling-clang" -std=c11 -U_DARWIN_C_SOURCE -U_DARWIN_UNLIMITED_GETGROUPS \
        -Wall -Wextra -Werror -c "$recipe/credential-boundaries/installed-groups.c" \
        -o "$work/installed-groups.o"
    for test_source in proc_start_cpu_time posix_spawn_exec_complete mincore_unaligned; do
        output="$work/${test_source//_/-}"
        test_inputs=()
        if [[ $test_source == posix_spawn_exec_complete ]]; then
            test_inputs=(-DTEST_INSTALLED_GROUPS -I"$recipe/credential-boundaries" "$work/installed-groups.o")
        fi
        "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
            "$DARLING_SRC/tests/src/$test_source.c" "${test_inputs[@]}" -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$output"
        "$SIGNER" "$output"
    done
    "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror -DTEST_UNATTACHED_STAT=1 "$recipe/ownership-persistence/ownership-persistence.c" \
        "$recipe/policy/legacy-stat.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$work/ownership"
    "$SIGNER" "$work/ownership"
    "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror "$recipe/file-identity/file-identity.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$work/file-identity"
    "$SIGNER" "$work/file-identity"
    "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
        "$DARLING_SRC/src/external/xnu/darling/tests/fcntl-ofd-locks.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$work/fcntl-ofd-locks"
    "$SIGNER" "$work/fcntl-ofd-locks"
    "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
        "$DARLING_SRC/src/external/xnu/darling/tests/getattrlist-basic-metadata.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$work/attributes"
    "$SIGNER" "$work/attributes"
    source "$recipe/ordinary-ipc/build.sh"
    build_ordinary_ipc "$BUILD_DIR" "$DARLING_PREFIX/libexec/darling" "$work"
    "$recipe/darling-clang" -std=c11 -U_DARWIN_C_SOURCE -U_DARWIN_UNLIMITED_GETGROUPS \
        -Wall -Wextra -Werror "$recipe/groups/guest-groups.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$work/guest-groups"
    "$SIGNER" "$work/guest-groups"
    cc -std=c11 -Wall -Wextra -Werror "$recipe/contracts/native-credentials.c" -o "$work/native-credentials"
    "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror "$recipe/command-contracts/command-probe.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$work/command-probe"
    "$SIGNER" "$work/command-probe"
    "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror -c \
        "$recipe/ordinary-fork/program.c" -o "$work/program.o"
    account_sources=(
        "$recipe/account-contracts/"{installed-groups,account-directory,account-pam}.c
    )
    "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror "$recipe/ordinary-fork/account.c" \
        "${account_sources[@]}" "$work/installed-groups.o" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -framework CoreFoundation -framework OpenDirectory -lpam \
        -o "$work/account"
    "$SIGNER" "$work/account"
    "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror \
        "$recipe/account-contracts/"{account-contract,account-reentrant}.c "${account_sources[@]}" "$work/installed-groups.o" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -framework CoreFoundation -framework OpenDirectory -lpam \
        -o "$work/account-contract"
    "$SIGNER" "$work/account-contract"
    mkdir "$work/pam-stage"
    for action in stage verify; do
        python3 -I -B "$recipe/pam_policy.py" "$action" --stage "$work/pam-stage" \
            --config "$BUILD_DIR/config.h" --receipt "$work/pam-service.json"
    done
    "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror -iquote "$SUDO_SRC/include" "$recipe/pam-contracts/ordinary-pty.c" \
        -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -lpam -lutil -o "$work/pam-tty"
    "$SIGNER" "$work/pam-tty"
    sha256sum "$work/pam-tty" "$work/pam-stage/etc/pam.d/sudo"
    sha256sum "$INPUT_MANIFEST" "$work/ownership" "$STAGE_DIR/opt/sudo-upstream/"{bin/sudo,sbin/visudo}
    if [[ $attached_stat == ON ]]; then
        # Reuse this clean CLI install and its exact source receipt. Keep the
        # system-layout build outside both VM roots and the isolated package.
        (
            export SUDO_LAYOUT=system BUILD_DIR="$work/sudo-system-build" STAGE_DIR="$work/sudo-system-stage"
            # Use the normal system recipe once, with its complete host
            # controls and delivery checks. This never applies the stage.
            export SUDO_DARLING_EXPERIMENT="$work" DARLING_ROOT="$DARLING_PREFIX/libexec/darling"
            export PYTHONDONTWRITEBYTECODE=1
            python3 -B "$recipe/run-phase.py" --phase system \
                --work "$work" --source-sha "$GITHUB_SHA" \
                --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" -- \
                bash "$recipe/build-system-layout.sh" >>"$work/build.log" 2>&1
            cmp "$INPUT_MANIFEST" "$BUILD_DIR/input-manifest.json"
            # Keep the system parser separate from the /opt build. Use the
            # pinned harness and its expected output without filtering stderr.
            suite="$work/system-policy"
            src="$SUDO_SRC/plugins/sudoers/regress"
            mkdir -p "$suite/regress/testsudoers"
            build_regression plugins/sudoers/testsudoers "$suite" >>"$work/build.log" 2>&1
            sed -e 's|@abs_srcdir@|/Volumes/SystemRoot/trial/regress|' \
                -e 's|@abs_builddir@|/opt/testsudoers-build/regress|' \
                -e 's|@SHELL@|/bin/bash|' -e 's|@JQ@|:|' "$src/harness.in" >"$suite/regress/harness"
            install -m644 "$src"/testsudoers/{test2.inc,group,passwd,test{2,3,4,5,17,21,22,23}.{sh,out.ok}} \
                "$suite/regress/testsudoers/"
            for probe in event-monitor event-relay event-nopty event-conversation; do
                build_event "$probe" "$STAGE_DIR/usr/libexec/sudo"
            done
            sha256sum "$work/logs/delivery-inventory.json" "$work/logs/delivery-files.json"
        )
    fi
fi
trap - EXIT
verify_source
cmp "$build/src/startup/mldr/mldr" "$work/stage/usr/libexec/darling/bin/mldr"
sha256sum "$build/src/startup/mldr/mldr" "$work/pins"
bash tools/upstream-sudo/ci-kvm-ready.sh
python3 -I -B tools/upstream-sudo/ordinary-fork/run.py
