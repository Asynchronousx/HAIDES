#!/bin/sh
# The browser job's entry, run on the CI runner itself with the Python the workflow sets up (the build image's
# version): the environment made from constraints.txt, the browser suite in headless Chrome over the fake app, then
# the gates. The runner's own Chrome is named by ADE_TEST_BROWSER (tests/e2e/cdp.py reads it; tools/gates.py inherits
# it); no other browser flag is added.
#
#     tools/ci_browser.sh                          # the whole suite
#     ADE_BROWSER_PART=2/3 tools/ci_browser.sh     # the second of three parts, each on a machine of its own
#
# The suite takes the best part of an hour on one runner: the workflow divides it. The gates run with the first part.
# A start-up failure (a page that never reached its first drawn state) passes alone: tools/run_browser.py runs the
# whole suite once, then each failed test alone, up to twice, and fails for a test that failed alone or for a run that
# broke (its exit code, its last line). The gates run once it has passed.
set -eu

cd "$(dirname -- "$0")/.."                                   # the checkout's root
python3 -m venv .venv                                        # the interpreter the workflow set up
# The install docs/development.md gives: wheels only, every version pinned by constraints.txt
.venv/bin/pip install --no-cache-dir --only-binary :all: -c constraints.txt -e '.[test]'
ADE_TEST_BROWSER=google-chrome                               # the runner's Chrome, by its name on the PATH
export ADE_TEST_BROWSER                                      # for the suite and for the gates' own pytest
part=${ADE_BROWSER_PART:-1/1}                                # this machine's part; none named: all of it
.venv/bin/python tools/run_browser.py --part "$part"         # its tests, then each failure alone: gating
case $part in                                                # once for the whole suite
1/*) .venv/bin/python tools/gates.py ;;                      # the gates: the plain ids, then the browser ids
esac
