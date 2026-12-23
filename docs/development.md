# Development

How to run the app from its source, run its checks, and build its packages. Every command below runs from the
repository's root unless it says otherwise. How the code is put together is in `docs/architecture.md`.

## What it needs

- Linux, or macOS from source (`docs/architecture.md`, «The two hosts»), and Python 3.14 (`pyproject.toml` asks
  for 3.14 or newer). On macOS, Homebrew's `python@3.14` will do.
- git, which the app runs read-only.
- Claude Code with background sessions (`claude --bg`, `claude agents`), as observed on version 2.1.322
  (`docs/sessions.md` gives the oldest version the app supports and the newest it was checked on).
- From source only: a browser of the Chromium family. The window opens in Google Chrome's app mode when the Flatpak
  `com.google.Chrome` is installed, else in the default browser (`xdg-open`); on macOS in the app mode of «Google
  Chrome», else «Chromium», else the default browser (`open`). The packages bring their own window.
- For the browser checks: Google Chrome, started headless: the Flatpak `com.google.Chrome`, unless the variable
  `ADE_TEST_BROWSER` names another (see «The CI»).
- For the desktop window and its checks: Node.js and npm.
- For the packages, and for the CI's checks run locally: podman. Every packaging step runs in a container; nothing
  is installed on the host.

## Run from source

    python3.14 -m venv .venv
    .venv/bin/pip install --only-binary :all: -c constraints.txt -e '.[test]'

`constraints.txt` pins every dependency, the dependencies' own included, and the install takes wheels only. The app
itself needs three libraries (`pyproject.toml`): aiohttp, watchfiles and Pygments. The `test` extra adds pytest, and
tree-sitter with its JavaScript grammar, which the guard uses to read the page's and the shell's modules.

The install puts the command `haides` in `.venv/bin/`; `.venv/bin/python -m ade` is the same command. `haides` alone starts
the backend and opens the window in a browser; `haides <command>` sends one command to the running backend. The README
says the rest. The window is an app-mode window of the first Chrome that starts: the Flatpak `com.google.Chrome`,
then `google-chrome`, `chromium` and `chromium-browser` from the `PATH`; with none of them, the default browser
(`xdg-open`). The one module that starts a browser is `ade/adapters/browser.py`.

### Install

From the repository's root, in a checkout whose `.venv/` already holds the dependencies, one command:

    .venv/bin/pip install --only-binary :all: -c constraints.txt -e .

In a fresh clone, first `python3.14 -m venv .venv`, then the same command with `-e '.[test]'` to add the tests'
tools. The install adds the command `haides` to `.venv/bin/`. To reach it from any shell, either call it by its full
path (`<the repository>/.venv/bin/haides`), or make a link to it yourself in a folder of your `PATH` (for example
`ln -s <the repository>/.venv/bin/haides ~/.local/bin/haides`); the install makes neither.

While git worktrees of this repository exist for a build, the package is left uninstalled on purpose: a command run
from the wrong folder then fails instead of importing another tree (run `.venv/bin/python -m ade` from a root).

### Start

    haides

`haides` alone starts the backend on `127.0.0.1` (a free port), opens the window and writes one line: the port, that
the window was opened, and that Ctrl+C there ends HAIDES while the sessions keep running. A second `haides` asks the
running backend for a new window instead of starting another. The window's address carries a one-time code that
works once, within 10 s; no address with the page's secret is ever printed.

**The demo, with made-up sessions** (no Claude Code needed):

    .venv/bin/python -m tests.fakes.app --scene whole

It runs the real backend and page over fakes: made-up sessions, a made-up checkout with its diff, artifacts,
subagents, and a pty that runs `cat -v` instead of a session, so what you type comes back as
the bytes it sent. It prints `ADDRESS http://127.0.0.1:<port>/<code>`: open that address within 10 s. It starts no session and
runs no `claude`; Ctrl+C ends it. Most made-up sessions say their folder is gone: only one has a folder on the fake
disk.

### Start with the desktop

The backend can start at login, without a window, so that it already runs before you open anything:

    haides --autostart on     # from the next login, the backend starts with the desktop, without a window
    haides --autostart status # on; off; on but switched off in the desktop's settings; on but its interpreter is gone
    haides --autostart off    # no longer

`on` writes one entry of the desktop's own autostart, `${XDG_CONFIG_HOME:-~/.config}/autostart/haides.desktop`, which
the desktop lists among its startup applications, where it can also be switched off. On macOS `on` writes a launch agent instead,
`~/Library/LaunchAgents/haides.backend.plist`, which launchd reads at the next login and which System Settings
(General, Login Items) lists, where it can be switched off; `on` then says so and never switches it on again itself. A program started by the
desktop does not read your shell's settings, so the entry carries the two values the app needs, as they are when you
run `on`: Claude Code's config folder (`CLAUDE_CONFIG_DIR`, when it is set) and your `PATH` (where `claude` is
found). Run `on` again after you change either, or after you move the checkout or its `.venv` (`status` then says
the interpreter is gone). `on` refuses, and says why, when `ade` does not import with this interpreter from this
checkout. `off` removes only the entry HAIDES wrote.

Then:

    haides                    # opens the window of the backend already running
    haides --no-window        # starts the backend without a window, apart from this terminal, if none runs
    haides --stop             # ends the backend (its process); the sessions keep running

`haides --stop` ends **the backend**, after checking that the process is HAIDES's own; it exits 0 (ended), 2 (none ran)
or 1 (refused, or still ending after 10 s). It is not `haides stop <session>`, a command of the table that stops **one
session**. Before an update of the checkout: `haides --stop`, update, then `haides --no-window` (or log in again) to start
it again. One backend runs per person: a second start, at login or typed, finds the first and starts nothing; `haides`
then asks the first one for a window. Each backend writes one line to its log when it starts
(`${XDG_DATA_HOME:-~/.local/share}/haides/haides.log`, `start.environment`): the config folder it reads, as `~/…`, and
whether `claude` was found on its `PATH`.

### The tests

From the repository's root:

    .venv/bin/python -m pytest -q -m "not timing" tests/     # the verifier: models, adapters, use cases, API, client, the guard
    .venv/bin/python -m pytest -q --e2e tests/e2e/           # the browser checks: headless Chrome over the fake app (about 16 min)
    .venv/bin/python tools/gates.py                          # the table of gates and extra rows, each by its tests
    .venv/bin/python tools/check_private.py                  # no tracked file holds a private detail
                                                             # (the login name is none once product.json states
                                                             # it as the public handle, unless git's user.name
                                                             # holds that word)

No test starts a Claude Code session: a `claude` that fails is first on the `PATH` (`tests/conftest.py`). The checks
on real sessions (`tests/e2e/test_real.py`) run only with `--e2e --e2e-real`, on a person's go,
inside a cap of sessions, in a throwaway folder. `tools/gates.py --list` prints each gate with the tests that prove
it, and for a gate of a real session what was seen when it last ran, or that it never ran.
The guard (`tests/test_guard.py`) holds the structure: 500 lines a module and 50 a function, imports that
point one way, one module that writes to a pty, every request of the page in one module (`ade/web/js/api.js`).

## Where things are

| folder | what it holds |
|---|---|
| `ade/model/` | the rules and data shapes: pure functions, no I/O, no clock |
| `ade/adapters/` | the only code that touches the outside: `claude`, git, the pty, files, the clock, the browser |
| `ade/usecases/` | what the window does, over the adapters; `ade/usecases/commands/` is the command table |
| `ade/api/` | the backend: who may ask, the page's routes and sockets, the control route |
| `ade/cli/` | the client, `haides <command>` |
| `ade/web/` | the page: `index.html`, its style sheets, `js/` (native ES modules), `vendor/` (the terminal widget) |
| `ade/launcher.py` | builds every object and runs the backend; `ade/__main__.py` is the `haides` command |
| `tests/` | one folder per layer, the browser checks in `tests/e2e/`, the fakes and the fake app in `tests/fakes/`, the guard in `tests/guard/` |
| `tools/` | `gates.py`, `check_private.py`, `freeze_contracts.py` (the contracts' lock), `record_fixtures.py` and `rewrite.py` (fixtures recorded read-only, with made-up values) |

Imports point one way: model ← adapters ← use cases ← api, cli and the page.

The documents in `docs/`, one line each:

- `docs/guide.md`: the window, by what you want to do, with pictures.
- `docs/architecture.md`: the layers and the way they depend, the adapters, the pushed state, the command table, the
  page, the desktop window, the seam of an optional layer, and where the structure is enforced.
- `docs/sessions.md`: the `claude` commands the app runs, its own sessions and those elsewhere, what it remembers and
  where, hide, restore and forget, and what it never does to a session.
- `docs/development.md`: the run from source and the fake app, the checks and their commands, the guard and the
  contracts lock, the packages and their smokes.
- `docs/security.md`: who the app defends against and how, what it does not defend against, and how to report a problem.

## The fake app

    .venv/bin/python -m tests.fakes.app --scene whole

The fake app (`tests/fakes/app.py`) runs the real backend and the real page over the fakes of `tests/fakes/`. It
starts no session and runs no `claude`. Its sessions are made up; selecting one attaches a real pty that runs
`cat -v`, so what is typed comes back as the bytes the pty received. It prints `ADDRESS http://127.0.0.1:<port>/<code>`
first; that address works once, within 10 s. Ctrl+C or SIGTERM ends it.

A **scene** changes the fakes before the backend is built, so that the window shows one situation: a checkout with
changes, a crowded list, a Claude Code that is missing or too old, a session to bring over. A scene is a module
`tests/fakes/scenes/<name>.py` with one function, `prepare(adapters, root)`; `--scene <name>` may be given several
times and runs in the order given. `--scene whole` fills every region of the window. `--layer <package>` gives that
package to the seam of an optional layer; `tests/fakes/layer_madeup/` is one. An unknown scene, or a layer that cannot
be imported, ends the fake app with exit code 2 before anything is served.

## The desktop window from source

    cd shell && npm ci

installs, from `shell/package-lock.json`, Electron and `electron-updater` into the shell's own `node_modules` folder.
The window is Electron's run of `shell/` (its `package.json` names `main.js`). Not packaged, it starts a backend only
when the environment variable `ADE_SHELL_BACKEND` holds the backend's command as a JSON array of words, used exactly
as given; the backend's mode for a window is `haides --shell`. With no such variable the window says so and starts
nothing. `shell/test/e2e/run.js` sets it to the fake app's command, with this tree's interpreter.

## The checks

| command | what it runs |
|---|---|
| `.venv/bin/python -m pytest -q -m "not timing" tests/` | the fast suite: the rules, the adapters' contracts, the use cases over fakes, the API and the client in process, the guard, the contracts lock, the documents' links |
| `.venv/bin/python -m pytest -q --e2e tests/e2e/` | the browser suite: headless Chrome over the fake app |
| `.venv/bin/python tools/run_browser.py` | the browser suite once, then each test that failed run again alone, up to twice: one that passes alone is named a start-up failure (a page that never reached its first drawn state inside the long run), one that fails twice fails the run, and so does a run that broke (an exit code other than 0 and 1, or no failed test named). Twice, not once, because two checks have passed only at their second try alone. Its last line is `BROWSER PASS: <n> passed, <k> start-up failures` or `BROWSER FAIL: …` |
| `.venv/bin/python -m pytest -q -m timing tests/` | the few checks that measure time, kept out of the fast suite |
| `.venv/bin/python tools/gates.py` | the tests named in its table of gates: the plain ones, then the browser ones |
| `cd shell && npm test` | the shell's unit checks, Node's own runner over `shell/test/unit/`, Electron and the updater faked |
| `cd shell && npm run e2e` | the shell, not packaged, over the fake app with no display; then the same shell started with its sandbox switched off, which must start nothing |

- **No check of the suites starts a Claude Code session.** `tests/conftest.py` puts a `claude` that only fails (exit
  code 97) first on the `PATH` for the whole run.
- **A browser check is collected only with `--e2e`.** Without it, the fast suite deselects them; nothing is skipped.
  The checks on real sessions, `tests/e2e/test_real.py`, are collected only with `--e2e --e2e-real` as well; they
  start real sessions in a throwaway folder and are never part of a suite.
- **Every Python check has a time bound**: 60 s, 300 s for a browser check, 1800 s for a check on real sessions. A
  check that waits for something that never comes fails instead of hanging the run.
- `tools/gates.py --list` prints its table and runs nothing: each gate with the tests that prove it, and for a gate
  of a real session what was seen when it last ran, or that it never ran. Run with no argument, it first checks that
  every test it names is collected (a missing one fails the run), then runs them.
- A check of private details, kept with the raw recordings it reads and outside the public tree, looks in every
  tracked file for the person's name, the home folder, a project folder of Claude Code's config folder, and a
  session id of the raw recordings. A hit names the file and the line, never the text.
- `npm run e2e` reads Electron's binary from its install, so `npm ci` comes first. It empties the environment, gives
  the run its own folders, starts Electron headless, and checks at the end that every process it started is gone.

Where the tests live:

| folder | what it holds |
|---|---|
| `tests/unit/` | pure rules and small shapes, no I/O; `tests/unit/model/` for `ade/model/` |
| `tests/contract/` | the adapters, against the real thing where that costs nothing, and the same assertions against their fakes |
| `tests/usecases/` | the use cases, over the fakes |
| `tests/api/`, `tests/cli/` | the aiohttp application in process, and the client, over the fakes; no browser |
| `tests/layer/` | the seam of an optional layer |
| `tests/e2e/` | the browser checks, and the harness that drives Chrome |
| `tests/fakes/` | the adapters' fakes, the fake app and its scenes |
| `tests/fixtures/` | recorded outputs, with made-up values, and the empty state |
| `tests/guard/` | the guard's rules, its exceptions and its matchers |

## The guard and the contracts lock

The guard is part of the fast suite: `tests/test_guard.py` runs every rule on the real tree. The rules hold the
budgets (500 lines a module, 50 a function, in Python, in the page and in the shell), the direction of imports, the
one home of each outside call, the page's and the shell's own limits and the seam of an optional layer;
`docs/architecture.md` lists them. Three things to know when one fails:

- **The violation is the message.** Each rule returns its violations as text, a file and a line each.
- **An exception has a reason.** `tests/guard/exceptions.py` maps a rule to the paths it lets through, each with a
  sentence that says why (a test refuses a reason shorter than 20 characters).
- **No test is skipped.** The rule refuses `pytest.skip`, `skipif`, `xfail` and their kin in the Python tests, and
  `skip`, `todo` and `only` in the shell's checks: a check runs, or it is not collected.

Each rule is proved to fire on made-up files in `tests/guard/test_matchers.py` (the shell's rules in
`tests/unit/test_shell_guard_rules.py`). `.venv/bin/python -m tests.guard.measure` prints the line count of every
module, the longest function and the import graph.

**The contracts lock**, `tests/contracts.lock`, holds every public name of `ade/` with its signature, every export of
the page's modules and every command of the table. `tests/test_contracts.py` fails when a name of the lock is removed
or changed, and lists an added name without failing; it also checks that every fake has its adapter's names and
signatures. After a change of a public name:

    .venv/bin/python tools/freeze_contracts.py --check     # what differs from the lock; writes nothing
    .venv/bin/python tools/freeze_contracts.py             # writes the lock again, to commit with the change

## The CI

Two workflows, under `.github/workflows/`. Each step of substance is one script of `tools/`, so that a developer runs
the same command:

| workflow, when | job | what it runs |
|---|---|---|
| `checks.yml`, on a push to `main` and on a pull request | checks | `tools/ci_container.sh`: the build image's `ci` stage, built with podman; in it, `tools/ci_checks.sh` on a copy of the tree: the environment from `constraints.txt`, the fast suite (the guard in it), `tools/freeze_contracts.py --check`, then `npm ci --ignore-scripts` and `npm test` in `shell/` |
| | browser | `tools/ci_browser.sh`, on the runner with the image's Python: the browser suite in the runner's Chrome (`ADE_TEST_BROWSER=google-chrome`) through `tools/run_browser.py`, each test that failed run again alone up to twice, then `tools/gates.py` |
| `release.yml`, on a tag `v*` | release | `tools/ci_release.sh`: `packaging/build.py all --release`, `packaging/smoke_backend.py`, `packaging/smoke_packages.py` on the four clean systems, then a draft release holding the packages and `SHA256SUMS`; a person publishes it |

Not in the CI: the checks that measure time (`-m timing`), the checks an optional layer brings with it, and the
shell's end-to-end harness (`npm run e2e`, which needs Electron's own binary).

The workflows only read the repository (`permissions: contents: read`); the release job alone may write, to make its
draft. Every action is pinned by its full commit hash, with its tag in a comment; a newer push cancels the run it
supersedes; every job has a time bound. `tests/unit/test_ci_workflow.py` holds these rules, and that the packaging
stage stays the last of `packaging/Containerfile` (`packaging/build.py image` builds the last).

**The CI's checks, run locally**, in the same container:

    tools/ci_container.sh [TREE]

builds the `ci` stage of `packaging/Containerfile` (the pinned base, Python and Node, and git from the same snapshot of
Ubuntu's archive; podman reuses its layers), then runs `tools/ci_checks.sh` over TREE, by default this tree, mounted
read-only and copied inside. A TREE that is no git repository is made one in the copy (`git init -q && git add -A`,
no commit): the guard lists the files of git's index. The container runs as the image's user `builder`, the caller's
account mapped to it, never as root, with the options of `packaging/build.py`'s own runs: no relabel of the tree, no
proxy variable passed. The image's own downloads are pinned by digest or checksum; pip and npm fetch the versions
`constraints.txt` and `shell/package-lock.json` pin.

**The browser checks' Chrome.** `tests/e2e/cdp.py` starts headless Chrome from the Flatpak `com.google.Chrome` and
removes its profile from the Flatpak's own temporary folder at the end. When the environment variable
`ADE_TEST_BROWSER` names an executable, a name on the `PATH` or an absolute path, that one is started instead, with the
same flags, and its profile stays where the test gave it. A generic variable such as `CHROME_BIN`, often set for
other tools, is never read.

## The packages

    python packaging/build.py <step> [--app <folder>] [--release]

`packaging/build.py` runs on the host with any Python 3.11 or newer. `image` builds the build image with podman; every
other step runs inside it, in a `podman run --rm` that sees the tree read-only and writes only into the folder `out`
of `packaging/`, which git ignores. The steps:

- `lock`: the two lockfiles, `packaging/requirements.txt` (one hash per wheel) and `packaging/package-lock.json`. Run
  when a pin changes.
- `image`: the build image, from `packaging/Containerfile` (Ubuntu, pinned by digest, with a dated snapshot of its
  archive).
- `backend`: the frozen backend, made with PyInstaller (`packaging/backend.spec`), with its manifest and listing; a
  second run compares its file list with the first.
- `standin`: a stand-in app that starts and quits, for trying the packaging without the real window.
- `packages`: the AppImage, the deb and the rpm of the app folder (`--app`, by default `shell/`), with their
  `SHA256SUMS`, each inspected inside the image (`packaging/inspect_packages.py`).
- `all`: `image`, `backend`, `packages`.

The product's name and identity come from `product.json`, the version, the description and the licence from
`pyproject.toml` (both read by `tools/product.py`); the licence, `AGPL-3.0-only`, is the one the deb's control field
and the rpm's `License` tag state, and the inspection reads both against it. Every value still a placeholder is
printed, and `--release` refuses to build with one, and with what a release may not ship: an `appId` under
`dev.placeholder.`, a `NOTICE` whose copyright line is still the placeholder, or one that differs from `product.json`'s
`copyright`. The About panel and `haides about` read the same two files at run time (`ade/adapters/product_files.py`):
from source the repository's, in the frozen backend a copy of each beside its package; an install that is not editable
has neither beside the package, and About says so. `repository` is empty or exactly `https://github.com/OWNER/NAME`;
any other form is refused by every build. Only `packaging/build.py … --release` names an update feed,
`<repository>/releases/latest/download` (the builder's `generic` provider): the targets are built one run each, and
after the inspection the AppImage run's feed file is copied beside the packages as `latest-linux.yml`, once every file
it names is one `SHA256SUMS` lists; `tools/ci_release.sh` uploads it with the packages and `SHA256SUMS`, after
checking that the workflow's repository is the one `product.json` names. Every other build carries no update feed, and
its window never checks for an update.

The smokes run on the host. Each starts throwaway containers with no network; `host` runs on this machine:

| command | what it proves |
|---|---|
| `python packaging/smoke_backend.py [--without-web]` | the frozen backend, in a stock Ubuntu 22.04, as an unprivileged user and with no `claude`: it serves its page, answers a command, says that Claude Code is absent, and ends cleanly |
| `python packaging/smoke_packages.py [<system>…]` | each package, installed as a person installs it (`deb-jammy`, `deb-noble`, `rpm-fedora`, `appimage-fedora`; `host` runs the extracted AppImage on this machine), starts with its sandbox on and its page reaches `ready` |
| `python packaging/smoke_update.py [build] [containers [<proof>…]] [host]` | a version finds, offers and installs the next one from an update feed served on the loopback, for each kind of package |
| `python packaging/scan_private.py` | no byte of the frozen backend or of a package holds a detail of the build machine |

## Before a change is merged

The commands above, run on the change from the repository's root. Each ends with exit code 0 when it passes.
