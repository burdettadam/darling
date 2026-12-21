#!/bin/bash
set -euo pipefail
script=$(realpath "$(dirname "$0")/pull-submodule-lfs.sh")
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export GIT_AUTHOR_NAME=Test GIT_COMMITTER_NAME=Test GIT_AUTHOR_EMAIL=t@example.invalid GIT_COMMITTER_EMAIL=t@example.invalid
export GIT_ALLOW_PROTOCOL=file
mkdir "$tmp/plain" "$tmp/with lfs" "$tmp/root"
for r in "$tmp/plain" "$tmp/with lfs" "$tmp/root"; do
 git -C "$r" init -q
 git -C "$r" commit -q --allow-empty -m init
done
(
 cd "$tmp/with lfs"
 git lfs install --local >/dev/null
 git lfs track '*.bin' >/dev/null
 printf 'real LFS payload' > file.bin
 git add .; git commit -qm 'LFS object'
)
(
 cd "$tmp/root"
 git submodule add -q "$tmp/plain" 'sub plain'
 GIT_LFS_SKIP_SMUDGE=1 git submodule add -q "$tmp/with lfs" 'sub lfs'
 git commit -qm modules
 grep -F "version https://git-lfs.github.com/spec/v1" "sub lfs/file.bin" 
 output=$(bash "$script")
 printf '%s\n' "$output"
 grep -F 'No LFS objects in' <<<"$output" | grep -F 'sub plain'
 grep -F 'Pulling LFS objects in' <<<"$output" | grep -F 'sub lfs'
 test "$(cat 'sub lfs/file.bin')" = 'real LFS payload'
)
# A failed LFS inventory must never masquerade as an empty repository.
mkdir "$tmp/bin"
real_git=$(command -v git)
export real_git
cat > "$tmp/bin/git" <<'WRAPPER'
#!/bin/bash
if [[ "${1-}" == lfs && "${2-}" == ls-files ]]; then exit 31; fi
exec "$real_git" "$@"
WRAPPER
chmod +x "$tmp/bin/git"
if (cd "$tmp/root"; PATH="$tmp/bin:$PATH" bash "$script"); then
    echo 'Unexpected success after failed LFS inventory' >&2
    exit 1
fi
