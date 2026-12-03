#!/bin/sh
# Offline regression for the shipped lane_run / glm_answer helpers and scripts/relay_run.py.
# Stub CLIs only; no network, no model, no account.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python3 -I "$here/test-lane-run.py"
