#!/usr/bin/env bash
# Reproduce the legacy Flask SECRET_KEY_FALLBACKS regression demo.
set -uo pipefail

git clone https://github.com/pallets/flask.git flask-demo || exit 2
cd flask-demo || exit 2
git checkout fb541598~1 || exit 2
git show fb541598:tests/test_basic.py > tests/test_basic.py || exit 2
python -m pip install -e . "pytest==8.3.5" || exit 2
git add -A || exit 2
catch --staged --skip-deps
code=$?
echo "exit code: $code (expected 1)"
test "$code" -eq 1
