#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run one synthetic driver. Preserve both partial output and the original exit.
set -euo pipefail
receipt=$1
mode=$2
shift 2
log=${receipt%.json}.log
for path in "$receipt" "$log"; do
    if [[ -e $path || -L $path ]]; then
        echo 'refusing to reuse an existing parity output' >&2
        exit 2
    fi
done
set -o noclobber
status=0
case "$mode" in
    stdout) "$@" > "$receipt" 2> "$log" || status=$? ;;
    file) "$@" --output "$receipt" 2> "$log" || status=$? ;;
    *) echo "unknown parity receipt mode" >&2; exit 2 ;;
esac
printf '\ndriver_exit=%s\n' "$status" >> "$log"
if [[ $status == 0 && ! -s "$receipt" ]]; then
    echo 'expected a nonempty parity receipt' >> "$log"
    status=1
fi
printf 'exit=%s\n' "$status" >> "$log"
cat "$log" >&2
exit "$status"
