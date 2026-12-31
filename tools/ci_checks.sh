#!/bin/sh
# The checks a CI runs, run INSIDE the build image's `ci` stage (tools/ci_container.sh starts it): on a writable copy
# of the tree given (by default /src, mounted read-only), the environment made from constraints.txt, the fast suite
# with the guard in it, the contracts lock, then the shell's unit checks. The first failure ends the run.
#
#     sh tools/ci_checks.sh [TREE]
#
# A copy that is no git repository (an exported folder) is made one, `git init -q && git add -A` with no commit: the
# guard reads the files of git's index, as it reads a CI's checkout. Left out of the copy: a virtual environment, the
# shell's installed modules and the packaging's output, which a developer's checkout may hold.
#
# Started as the container's first process, this script has PID 1, and every check it ran would have PID 1 as its
# parent: a check of `ade --stop` refuses to signal its own parent and, before that, PID 1 (the system's init), so
# it could not tell the two refusals apart. The checks then run in a child of this script, as on any machine.
set -eu

if [ "$$" -eq 1 ]; then                                      # the container's first process
    sh "$0" "$@"                                             # the same script, as a child: its checks' parent is it
    exit 0                                                   # reached only when the child passed (set -e)
fi
src=$(CDPATH= cd -- "${1:-/src}" && pwd)                     # the tree, read-only
work=$(mktemp -d "${TMPDIR:-/tmp}/checks.XXXXXX")            # its copy, new and writable
# Every file of the tree, its mode kept, but what a run builds; through a file, so that a failed read stops the run
tar -C "$src" --exclude=./.venv --exclude=./shell/node_modules --exclude=./packaging/out -cf "$work.tar" .
tar -C "$work" -xf "$work.tar"                               # the copy
cd "$work"                                                   # every check runs in the copy
if [ ! -e .git ]; then                                       # an exported tree: no repository
    git init -q && git add -A                                # the index the guard reads; nothing committed
fi
python3 -m venv .venv                                        # the image's interpreter, the tree's own environment
# The install docs/development.md gives: wheels only, every version pinned by constraints.txt
.venv/bin/pip install --no-cache-dir --only-binary :all: -c constraints.txt -e '.[test]'
.venv/bin/python -m pytest -q -n auto --dist worksteal -m "not timing" tests/  # the fast suite, the guard in it
.venv/bin/python tools/freeze_contracts.py --check          # the contracts lock: nothing removed or changed
cd shell                                                     # the desktop window's modules
npm ci --ignore-scripts --no-audit --no-fund                 # from shell/package-lock.json, no install script run
npm test                                                     # Node's own runner over shell/test/unit/, Electron faked
