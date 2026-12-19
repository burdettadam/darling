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
printf '%s\n' 'Defaults editor=/opt/ordinary-editor.sh' | /usr/bin/cmp - "$2"
printf '%s\n' '# ordinary editor completed' >>"$2"
