#!/bin/sh
# Ordinary editor for a single disposable visudo document. No active policy.
set -eu
test "$#" = 2
test "$1" = --
test "$2" = '/opt/visudo-check/sample file.tmp'
test "$DARLING_EDITOR_EMPTY" = ''
test "$DARLING_EDITOR_TEXT" = 'first line
second line = two words'
test -f "$2" && test ! -L "$2" || exit 1
document="${2%.tmp}"
case "$DARLING_EDIT_PASS" in
    first)
        # The parent visudo is waiting for this editor, so its lock must
        # still be held. Never recurse if a contender reaches the editor.
        mkdir /opt/visudo-check/first-editor
        rc=0
        DARLING_EDIT_PASS=contender /opt/sudo-upstream/sbin/visudo -f "$document" \
            </dev/null >/opt/visudo-check/contender.log 2>&1 || rc=$?
        # The isolated package belongs to the ordinary guest. Require both
        # upstream diagnostics in order, including the ownership refusal.
        if [ "$rc" != 1 ] || ! printf '%s\n' \
            'visudo: /opt/sudo-upstream/etc/sudo.conf is owned by uid 1000, should be 0' \
            "visudo: $document busy, try again later" | /usr/bin/cmp - /opt/visudo-check/contender.log; then
            echo "FAIL: competing visudo status=$rc" >&2
            cat /opt/visudo-check/contender.log >&2
            exit 1
        fi
        printf '%s\n' 'Defaults editor=/opt/ordinary-editor.sh' | /usr/bin/cmp - "$2"
        printf '%s\n' '# ordinary editor completed' >>"$2"
        ;;
    second)
        printf '%s\n' 'Defaults editor=/opt/ordinary-editor.sh' '# ordinary editor completed' |
            /usr/bin/cmp - "$2"
        printf '%s\n' '# second edit completed' >>"$2"
        ;;
    *) exit 1 ;;
esac
