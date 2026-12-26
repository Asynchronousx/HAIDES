#!/bin/sh
# The tag's entry on a machine of the second or the third system, run on the CI runner: that system's packages, built as
# a release, then installed and used there as a person does (tests/native/lab_packaged.py --release). It writes in the
# account's own folders and takes the screen: only on a machine that is thrown away afterwards. What a person is given,
# its checksums and the file the installed copies ask for are left in out/packages, for the release job: that one alone
# makes the draft (tools/ci_release.sh). Nothing is published.
#
#     tools/ci_native.sh          # the workflow's Python, the version the packages are built with
set -eu

cd "$(dirname -- "$0")/.."                                   # the checkout's root
# The install docs/development.md gives: wheels only, every version pinned by constraints.txt
python -m pip install --no-cache-dir --only-binary :all: -c constraints.txt -e '.[test]'
python tests/native/lab_packaged.py --release                # the build, its inspection, the story: gating
