#!/usr/bin/env bash
# Bootstrap the CPU example. Keep Python packages local to this example.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
runner="$here/runner"
if [[ ! -f "$runner/run.py" ]]; then
    runner="$here/../../rulf-pen-run-06"
fi
if [[ -n "${CATCH_PYTHON:-}" ]]; then
    py="$CATCH_PYTHON"
else
    envdir="$here/.catch-venv"
    py="$envdir/bin/python"
    if [[ ! -d "$envdir" ]]; then
        python3.12 -IB -m venv "$envdir"
    fi
    if [[ ! -x "$py" ]]; then
        echo "Incomplete .catch-venv. Use a clean copy or set CATCH_PYTHON." >&2
        exit 1
    fi
    if ! cmp -s "$runner/requirements.lock" "$envdir/installed.lock"; then
        "$py" -IB -m pip install --only-binary=:all: -r "$runner/requirements.lock"
        cp "$runner/requirements.lock" "$envdir/installed.lock"
    fi
fi
if [[ -n "${CATCH_INPUTS:-}" ]]; then
    "$py" -IBS "$runner/prepare.py" --from-dir "$CATCH_INPUTS"
elif [[ ! -f "$runner/sources/start.py" ]]; then
    "$py" -IBS "$runner/prepare.py" --fetch
fi
"$py" -IBS "$runner/prepare.py" --check
exec "$py" -IB "$here/catch.py" --simulate "$@"
