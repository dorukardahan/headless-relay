#!/bin/sh
# Offline regression for the agy batch sketch in SKILL.md ("Batch jobs: parallel agy lanes").
# Stub agy_run only; no agy, no model, no account. Extra shells (e.g. a bash 3.2 build):
# HEADLESS_RELAY_TEST_SHELLS=/path/to/bash32 sh scripts/regression-agy-batch.sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python3 -I "$here/test-agy-batch.py"
