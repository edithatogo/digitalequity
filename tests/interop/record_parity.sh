#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run one synthetic driver. Preserve both partial output and the original exit.
set -euo pipefail
receipt=$1
mode=$2
shift 2
log=${receipt%.json}.log
status=0
case "$mode" in
    stdout) "$@" > "$receipt" 2> "$log" || status=$? ;;
    file) "$@" --output "$receipt" 2> "$log" || status=$? ;;
    *) echo "unknown parity receipt mode" >&2; exit 2 ;;
esac
if [[ $status == 0 && ! -s "$receipt" ]]; then
    echo 'expected a nonempty parity receipt' >> "$log"
    status=1
fi
printf '\nexit=%s\n' "$status" >> "$log"
cat "$log" >&2
exit "$status"
