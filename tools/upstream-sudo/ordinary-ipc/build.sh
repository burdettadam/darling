# Shared by the ordinary CLI VM and the independent contract runner.
# Callers install the signed files in their own disposable environments.
build_ordinary_ipc() {
    local build_dir=$1 runtime=$2 output=$3
    local fixture name source
    local -a libraries
    for fixture in mach-ipc-contract:mach_ipc_contract.c mach-portsets:mach_portset_extract_member.c mach-ool-descriptors:mach-ool-descriptors.c; do
        name=${fixture%%:*}
        source=${fixture#*:}
        libraries=()
        [[ $name != mach-ipc-contract ]] || libraries=(-lbsm)
        BUILD_DIR="$build_dir" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
            "$DARLING_SRC/tests/src/$source" -Wl,-syslibroot,"$runtime" \
            "${libraries[@]}" -o "$output/$name" || return
        "$SIGNER" "$output/$name" || return
    done
}
