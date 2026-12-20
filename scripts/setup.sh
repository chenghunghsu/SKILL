#!/bin/sh
set -eu
here=$(CDPATH= cd "$(dirname "$0")" && pwd)
python3 -B "$here/install.py" "$@"
for opt in "$@"; do
    if [ "$opt" = "--apply" ]; then
        python3 -B "$here/doctor.py"
        break
    fi
done
