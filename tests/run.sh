#!/bin/sh
# Run every test in its own process, one per core and at most six at a time. HERDR_BIN picks the Herdr to test.
cd "$(dirname "$0")" || exit 1
python3 test_homerow.py || exit 1
cores=$(getconf _NPROCESSORS_ONLN)
[ "$cores" -le 6 ] || cores=6
python3 - <<'PY' | xargs -n 1 -P "$cores" python3 -m unittest
import unittest
for suite in unittest.defaultTestLoader.discover(".", "test_herdr.py"):
    for case in suite:
        for test in case:
            print(test.id())
PY
