"""One first-run state of a package, in a throwaway container (`--network none`), run by `packaging/smoke_systems.py`;
never by hand, never on the host (the packaged app binds a fixed loopback port there). `python3 -I smoke_state.py
--expect-kind <kind> --shot <png> [--claude-dir <folder>] (--start <program> --resources <folder> [--appdir <folder>
--appimage <file>] | --direct <file> [--direct-arg <word>]) [--work <folder>]`.

`smoke_app.py` is loaded from its file (as it loads `proc_tree.py`) and its pieces are reused as they are: the emptied
environment (`folders`), the start (`started`), the page's `ready`, the `sandbox` check, `cdp`, the `close` as a person
closes the window and the end with nothing left (`ended`). Added here:
- `--claude-dir`: a folder put at the END of the app's PATH (the mounted Claude Code program, or the too-old stand-in),
  with `CLAUDE_CONFIG_DIR` an empty folder of the run. Before the app starts, `claude --version` and `claude auth
  status --json` run through it with the same environment, timed, and what they print is recorded; a program that does
  not start at all ends the run as SKIPPED (exit code 3), with that evidence.
- `--expect-kind`: `claude-absent`, `claude-not-logged-in` or `claude-too-old`. The words expected are the app's own,
  from `ade/model/claude/supported.py` (`verdict`, pure). `<resources>/backend/ade state` must answer,
  polled, with `terminal.card.kind` that kind, the card's title and lines those words, and `rows_problem` of kind
  `claude` with the verdict's line; the page must draw the card's words and the list's bar must say the line. Signed
  out, the person icon must say `out` with its dot drawn, and the menu, opened by a press of the mouse on the icon,
  must say «Not signed in» and «sign in» (`ade/web/js/account_menu.js`).
- `--shot`: one picture through the debugging port, `Page.captureScreenshot` on the page's target: it is the page as
  Chromium draws it (HAIDES's own top bar included, it is part of the page), not Electron's window around it. The
  headless platform's screen is 1×1 unless given a size, and the window never grows past it: `SCREEN` gives 1440×900
  (the only switch beyond `smoke_app`'s), so the window takes its own default size.
- `--direct`: the AppImage file started as a person starts it (not extracted; `--direct-arg` for a word of its runtime
  such as `--appimage-extract-and-run`). What happens is recorded: a refusal before any window (its words and exit
  code: exit code 4), the shell's own message page, or a start, which then gets the checks above with the resources
  read from the running backend's command line.
Exit code 0 when every check passed, 1 at the first that is not so (one line says what), 3 skipped, 4 no window.
"""
from __future__ import annotations

import argparse                                                              # the command line
import base64                                                                # the picture's bytes
import importlib.util                                                        # smoke_app.py, by path
import json                                                                  # the page's and the backend's answers
import os                                                                    # the user id, the PATH's separator
import shutil                                                                # which programs exist
import subprocess                                                            # the backend's client, claude
import sys                                                                   # the exit code
import time                                                                  # the bounds
from pathlib import Path                                                     # the tree
from types import SimpleNamespace                                            # smoke_app's `args`, for the direct run

HERE = Path(__file__).resolve().parent                                       # packaging/ (no package)
REPO = HERE.parent                                                           # the worktree, /src in a container


def _load(name: str, path: Path):
    """A module loaded from its file, as `smoke_app` loads `proc_tree`."""
    spec = importlib.util.spec_from_file_location(name, path)                # by its path
    loaded = importlib.util.module_from_spec(spec)                           # not run yet
    sys.modules[name] = loaded                                               # a dataclass looks its module up there
    spec.loader.exec_module(loaded)                                          # its names defined
    return loaded                                                            # the module


APP = _load("smoke_app", HERE / "smoke_app.py")                              # the package smoke, reused as it is
sys.path.insert(0, str(REPO))                                                # the app by its name: `-I` leaves it out
from ade.model.claude import supported as WORDS                              # noqa: E402  its first-run words (pure)
SmokeFailed = APP.SmokeFailed                                                # one failure type for both modules
CLAUDE_S = 60.0                                                              # each `claude` of the pre-check, at most
SIGNED_OUT = ("Not signed in", "sign in")                                    # the menu's words (account_menu.js:174)
OUT_FIELDS = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}  # claude/cli.SIGNED_OUT
SCREEN = "--ozone-override-screen-size=1440,900"                             # the headless platform's screen is 1×1
# without it, and the window takes the work area's size (window_state.js:141): a Chromium switch of that platform
PROBE = """(() => {
  const card = document.querySelector('.pane-card');
  const icon = document.querySelector('.tb-account');
  const dot = icon && icon.querySelector('.tb-dot');
  const menu = document.getElementById('tb-menu');
  return JSON.stringify({
    card: card ? {kind: card.dataset.kind || null, text: card.innerText, shown: card.getClientRects().length > 0} : null,
    bars: [...document.querySelectorAll('.problem')].filter((e) => !e.hidden).map((e) => e.textContent),
    account: icon ? icon.dataset.state : null, dot: dot ? getComputedStyle(dot).display : null,
    menu: menu && !menu.hidden ? menu.innerText : null,
    title: document.title, size: [window.innerWidth, window.innerHeight]});
})()"""                                                                      # what the page draws, read in it


class Skipped(Exception):
    """The Claude Code program does not start on this system: the state cannot be tried here."""


class NoWindow(Exception):
    """The direct start ended before any window: recorded, its words in the message."""


def said(text: str) -> None:
    """One line of this smoke's report."""
    print(f"smoke-state: {text}", flush=True)                                # flushed: read as it comes


def environment(work: Path, args) -> dict:
    """`smoke_app.folders`' emptied environment, plus the claude folder at the PATH's end and an empty config folder."""
    env = APP.folders(work, args)                                            # no claude on /usr/bin:/bin, checked there
    if args.claude_dir:                                                      # a claude given on purpose
        config = work / "claude-config"                                      # Claude Code's own folder, empty
        config.mkdir(parents=True, exist_ok=True)                            # made, nothing in it
        env["PATH"] = env["PATH"] + os.pathsep + str(args.claude_dir)        # at the END of the PATH
        env["CLAUDE_CONFIG_DIR"] = str(config)                               # never the default under HOME
    return env                                                               # explicit, nothing inherited


def claude_said(env: dict, argv: list[str]) -> "tuple[int | None, str, float]":
    """One run of the claude on `env`'s PATH: its exit code (None: it did not end within the bound), what it printed
    on both streams, and the seconds it took. `Skipped` when it cannot start at all."""
    program = shutil.which("claude", path=env["PATH"])                       # the one the app would run
    began = time.monotonic()                                                 # timed
    try:
        done = subprocess.run([program or "claude", *argv], env=env, cwd=env["HOME"], capture_output=True,
                              text=True, timeout=CLAUDE_S, check=False)      # the emptied environment
    except subprocess.TimeoutExpired as late:                                # it ran on
        return None, f"{late.stdout or ''}{late.stderr or ''}".strip(), CLAUDE_S  # said as a hang
    except OSError as error:                                                 # it cannot be executed here
        raise Skipped(f"`claude {' '.join(argv)}` cannot start: {error}") from None
    return done.returncode, (done.stdout + done.stderr).strip(), time.monotonic() - began  # code, words, time


def precheck(env: dict) -> str:
    """`claude --version` and `claude auth status --json` through the given folder, recorded; the version line."""
    code, text, took = claude_said(env, ["--version"])                       # the version line
    said(f"pre-check `claude --version`: exit {code} in {took:.2f} s: {text[:300]!r}")  # recorded as printed
    if code != 0 and (code in (126, 127) or "GLIBC" in text or "not found" in text):  # the program did not run
        raise Skipped(f"`claude --version` did not run here (exit {code}): {text[:300]!r}")
    status_code, status, took = claude_said(env, ["auth", "status", "--json"])  # the sign-in, as the app reads it
    said(f"pre-check `claude auth status --json; echo $?`: {status[:400]!r} / {status_code} in {took:.2f} s")
    try:
        parsed = json.loads(status)                                          # the object, when it is one
    except ValueError:                                                       # another shape
        parsed = None                                                        # said below
    out = (status_code == 1 and isinstance(parsed, dict) and "apiKeySource" not in parsed
           and all(parsed.get(k) == v for k, v in OUT_FIELDS.items()))       # `ClaudeCli.login`'s own rule
    more = sorted(set(parsed) - set(OUT_FIELDS)) if isinstance(parsed, dict) else []  # keys beyond the three
    verdict = ("signed out as `ClaudeCli.login` reads it (exit 1, the three fields, no apiKeySource)" if out
               else "FINDING: not the signed-out answer `ClaudeCli.login` reads")  # said either way
    said(f"pre-check: {verdict}; keys beyond the three: {more}")             # recorded
    return text                                                              # the version line, for the words


def expected(kind: str, version_line: str):
    """The verdict the app must draw for `kind`, made by the app's own `verdict` from what was read."""
    found = kind != WORDS.ABSENT                                             # a claude given, or not
    version = WORDS.parse_version(version_line) if found else None           # as the app parses it
    want = WORDS.verdict(found, version, False if found else None)           # signed out whenever one is given
    if want is None or want.kind != kind:                                    # the expectation itself is wrong
        raise SmokeFailed(f"the app's own rule gives {want and want.kind!r} for {kind!r} ({version_line!r})")
    return want                                                              # kind, line, title, lines


def backend_state(resources: Path, env: dict) -> dict:
    """`<resources>/backend/ade state`'s pushed state (the frozen backend as the client)."""
    done = subprocess.run([str(resources / "backend" / "ade"), "state"], env=env, capture_output=True, text=True,
                          timeout=APP.BOUND_S, check=False)                  # bounded
    if done.returncode != 0:                                                 # refused, or no backend
        raise SmokeFailed(f"`backend/ade state` ended with {done.returncode}: {done.stderr.strip()[:200]}")
    return json.loads(done.stdout).get("result") or {}                       # the pushed state


def state_verdict(resources: Path, env: dict, want) -> None:
    """The backend says `want`, polled: the card's kind, title and lines, and the bar's problem with its line."""
    end, seen = time.monotonic() + 2 * APP.BOUND_S, None                     # the first read may take a while
    while time.monotonic() < end:                                            # not yet past it
        result = backend_state(resources, env)                               # one answer
        card = (result.get("terminal") or {}).get("card") or {}              # the pane's card
        problem = result.get("rows_problem") or {}                           # the bar's problem
        seen = {"card": [card.get("kind"), card.get("title"), card.get("lines")],
                "rows_problem": [problem.get("kind"), problem.get("message")]}  # what the check reads
        if seen == {"card": [want.kind, want.title, list(want.lines)], "rows_problem": ["claude", want.line]}:
            said(f"backend/ade state: terminal.card.kind={want.kind}, rows_problem.kind=claude; the card's title, "
                 f"lines and the bar's line are supported.py's words: {json.dumps(seen, ensure_ascii=False)}")
            return                                                           # as the app's rule says
        time.sleep(0.5)                                                      # read again
    raise SmokeFailed(f"the backend did not say {want.kind} within {2 * APP.BOUND_S:.0f} s; last: "
                      f"{json.dumps(seen, ensure_ascii=False)}")


def page_read(page: dict) -> dict:
    """What the page draws now (`PROBE`)."""
    answer = APP.cdp(page["webSocketDebuggerUrl"], "Runtime.evaluate", {"expression": PROBE, "returnByValue": True})
    return json.loads(answer.get("result", {}).get("result", {}).get("value") or "{}")  # parsed in Python


def page_words(page: dict, want) -> dict:
    """The page draws the card's words and the bar's line; signed out, the icon's state `out` with its dot."""
    end, drawn = time.monotonic() + APP.BOUND_S, {}                          # bounded; the last read
    while time.monotonic() < end:                                            # not yet past it
        drawn = page_read(page)                                              # one read
        card = drawn.get("card") or {}                                       # the pane's card
        words = card.get("shown") and all(w in (card.get("text") or "") for w in (want.title, *want.lines))
        bar = want.line in (drawn.get("bars") or [])                         # the list's bar, word for word
        account = want.kind != WORDS.NOT_LOGGED_IN or (drawn.get("account") == "out" and drawn.get("dot") == "block")
        if words and bar and account and card.get("kind") == want.kind:      # all drawn
            said(f"the page draws it: {json.dumps(drawn, ensure_ascii=False)}")  # recorded whole
            return drawn                                                     # for the report
        time.sleep(0.5)                                                      # read again
    raise SmokeFailed(f"the page did not draw {want.kind} within {APP.BOUND_S:.0f} s; last: "
                      f"{json.dumps(drawn, ensure_ascii=False)}")


def press(page: dict, selector: str) -> None:
    """A press of the mouse's left button in the middle of `selector`'s box, through the debugging port."""
    box = APP.cdp(page["webSocketDebuggerUrl"], "Runtime.evaluate", {"returnByValue": True, "expression":
                  f"JSON.stringify(document.querySelector({json.dumps(selector)}).getBoundingClientRect())"})
    rect = json.loads(box["result"]["result"]["value"])                      # x, y, width, height
    x, y = rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2     # its middle
    for kind in ("mouseMoved", "mousePressed", "mouseReleased"):             # as a mouse does it
        APP.cdp(page["webSocketDebuggerUrl"], "Input.dispatchMouseEvent",
                {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1})  # one event each


def signed_out_menu(page: dict) -> None:
    """The person icon pressed: its menu says «Not signed in» and «sign in», read again after its fresh read."""
    press(page, ".tb-account")                                               # the icon, pressed
    end, menu = time.monotonic() + APP.BOUND_S, None                         # bounded; the last words
    while time.monotonic() < end:                                            # not yet past it
        menu = page_read(page).get("menu")                                   # the menu's words, None while closed
        if menu and all(word in menu for word in SIGNED_OUT):                # both there
            said(f"the account menu, opened by a press on the icon: {menu!r}")  # recorded
            return                                                           # left open for the picture
        time.sleep(0.5)                                                      # read again
    raise SmokeFailed(f"the account menu did not say {SIGNED_OUT} within {APP.BOUND_S:.0f} s (last: {menu!r})")


def shot(page: dict, path: Path) -> None:
    """One picture of the page through the debugging port (`Page.captureScreenshot` on the page's target)."""
    answer = APP.cdp(page["webSocketDebuggerUrl"], "Page.captureScreenshot", {"format": "png"})  # the page drawn
    data = (answer.get("result") or {}).get("data")                          # base64 PNG
    if not data:                                                             # refused
        raise SmokeFailed(f"Page.captureScreenshot gave no picture: {answer.get('error')}")
    path.write_bytes(base64.b64decode(data))                                 # the evidence
    said(f"picture of the page: {path} ({path.stat().st_size} bytes)")       # where


def checked(port: int, app, tree, page: dict, resources: Path, env: dict, args, want) -> None:
    """With the page ready: the sandbox, the backend, the verdict, the words, the menu, the picture, the close."""
    APP.sandbox(tree, app)                                                   # no --no-sandbox, renderers namespaced
    if not tree.backends():                                                  # the shell's child
        raise SmokeFailed("no backend/ade --shell among the app's processes")
    state_verdict(resources, env, want)                                      # the backend's words
    page_words(page, want)                                                   # the page's words
    if want.kind == WORDS.NOT_LOGGED_IN:                                     # signed out: the account's menu too
        signed_out_menu(page)                                                # opened, left open for the picture
    shot(page, args.shot)                                                    # one picture
    APP.close(port, page)                                                    # as a person closes it
    APP.ended(app, tree, "closing the window", 0)                            # exit 0, nothing left


def run_state(args) -> None:
    """A package started as the existing smoke starts it, in the state given by `--claude-dir`, checked whole."""
    work = args.work or Path("/tmp/smoke")                                   # the run's own folder
    if args.appimage and not args.appdir.exists():                           # the AppImage, not extracted yet
        APP.extract(args.appimage, args.appdir.parent)                       # by its own runtime
    APP.install_facts(args)                                                  # recorded
    env = environment(work, args)                                            # emptied, the claude folder last
    want = expected(args.expect_kind, precheck(env) if args.claude_dir else "")  # the app's words for it
    port = APP.free_port()                                                   # the debugging port
    switches = ["--ozone-platform=headless", SCREEN, "--disable-gpu", f"--remote-debugging-port={port}"]  # Chromium's
    app, tree = APP.started([str(args.start), *switches], env, work, "main")  # the app
    try:
        try:
            page = APP.ready(port, app)                                      # the page ready
        except SmokeFailed:                                                  # maybe a refused sandbox
            APP.refused_at_start(app, work, "main")                          # said in its own words
            raise                                                            # else as it was
        checked(port, app, tree, page, args.resources, env, args, want)      # everything after ready
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    APP.stand_in(work, args)                                                 # what the stand-in shell saw


def system_facts() -> None:
    """Recorded for a direct start: the user, user namespaces, /dev/fuse, libfuse.so.2 and fusermount here."""
    userns = subprocess.run(["unshare", "--user", "true"], capture_output=True, check=False).returncode == 0
    ldconfig = shutil.which("ldconfig", path="/sbin:/usr/sbin:/usr/bin:/bin")  # the loader's cache reader
    cache = subprocess.run([ldconfig, "-p"], capture_output=True, text=True, check=False).stdout if ldconfig else ""
    said(f"uid {os.getuid()}; `unshare --user true`: {'works' if userns else 'refused'}; /dev/fuse: "
         f"{'present' if os.path.exists('/dev/fuse') else 'absent'}; libfuse.so.2: "
         f"{'found' if 'libfuse.so.2' in cache else 'not found'}; fusermount: {shutil.which('fusermount') or 'none'};"
         f" fusermount3: {shutil.which('fusermount3') or 'none'}")          # what decides a FUSE mount
    os_release = Path("/etc/os-release").read_text().splitlines() if Path("/etc/os-release").exists() else []
    said(f"system: {next((l for l in os_release if l.startswith('PRETTY_NAME=')), 'unknown')}")  # which one


def data_words(page: dict) -> str:
    """The words of a `data:` page ("" for the launch page while it loads, which says none, or a page gone)."""
    try:
        answer = APP.cdp(page["webSocketDebuggerUrl"], "Runtime.evaluate", {
            "expression": "document.body ? document.body.innerText.trim() : ''", "returnByValue": True})
    except Exception:                                                        # it navigated away mid-read: read again
        return ""                                                            # no words yet
    return answer.get("result", {}).get("result", {}).get("value") or ""     # its text


def first_page(port: int, app, bound: float) -> "dict | None":
    """The backend's page (`http://127.0.0.1:`), or a `data:` page that says something (the shell's message, or the
    launch page's failure words; the launch page while it loads says nothing and is waited past), or None when the
    app ended first; `SmokeFailed` when none came within `bound`."""
    end = time.monotonic() + bound                                           # bounded
    while time.monotonic() < end:                                            # not yet past it
        pages = [t for t in APP.get_json(port, "/json/list") or [] if t.get("type") == "page"]  # every page now
        backend = [t for t in pages if t.get("url", "").startswith("http://127.0.0.1:")]  # the window's page
        if backend:                                                          # it came
            return backend[0]                                                # its target
        said_pages = [t for t in pages if t.get("url", "").startswith("data:") and data_words(t)]  # with words
        if said_pages:                                                       # a message, or a failure
            return said_pages[0]                                             # its target
        if app.poll() is not None:                                           # ended with no page
            return None                                                      # said by the caller
        time.sleep(0.3)                                                      # asked again
    raise SmokeFailed(f"no page and no end within {bound:.0f} s")            # a hang


def resources_of(tree) -> Path:
    """The resources folder of the running backend, read from its command line (`…/resources/backend/ade --shell`)."""
    for words in (tree.commands[p] for p in tree.backends()):                # each backend seen
        for word in words.split():                                           # its words
            if word.endswith("/backend/ade"):                                # the executable
                return Path(word).parent.parent                              # …/resources
    raise SmokeFailed("no backend/ade --shell among the app's processes")    # none ran


def ended_early(app, work: Path) -> None:
    """The direct start ended before any window: its exit code and its last words, as `NoWindow`."""
    lines = [line for name in ("direct.out", "direct.err")                   # both streams
             for line in (work / name).read_text(errors="replace").splitlines() if line.strip()]
    raise NoWindow(f"ended with exit code {app.poll()} before any window; it said: {lines[-6:]}")


def message_page(port: int, app, tree, page: dict, args) -> None:
    """The shell's own message (a `data:` page): its words recorded, its picture, closed as a person closes it."""
    text = APP.cdp(page["webSocketDebuggerUrl"], "Runtime.evaluate", {
        "expression": "document.body.innerText", "returnByValue": True})["result"]["result"].get("value")
    added = [tree.commands[p] for p in tree.seen if "--no-sandbox" in tree.commands[p].split()]  # the launcher's switch
    said(f"the shell's message page instead of the window: {text!r}; processes started with --no-sandbox: "
         f"{len(added)}")                                                    # recorded
    shot(page, args.shot)                                                    # its picture
    APP.close(port, page)                                                    # closed as a person closes it
    try:
        code = app.wait(timeout=APP.BOUND_S)                                 # its end, whatever its code
    except subprocess.TimeoutExpired:                                        # still there
        raise SmokeFailed("the message was closed and the app did not end") from None
    time.sleep(1.0)                                                          # the children reaped
    tree.stop()                                                              # reading ends
    if tree.alive():                                                         # something left
        raise SmokeFailed(f"left running after the message: {[tree.commands[p] for p in tree.alive()]}")
    raise NoWindow(f"the shell's message, closed: exit code {code}, nothing left: {text!r}")  # no window


def run_direct(args) -> None:
    """The file started as a person starts it; a refusal recorded (`NoWindow`), a start checked as `run_state`."""
    work = args.work or Path("/tmp/smoke")                                   # the run's own folder
    system_facts()                                                           # what decides the start
    env = environment(work, SimpleNamespace(appdir=None, appimage=None, claude_dir=args.claude_dir))  # no APPDIR
    want = expected(args.expect_kind, precheck(env) if args.claude_dir else "")  # the app's words for it
    port = APP.free_port()                                                   # the debugging port
    argv = [str(args.direct), *args.direct_arg, "--ozone-platform=headless", SCREEN, "--disable-gpu",
            f"--remote-debugging-port={port}"]                               # the file, its runtime's word, Chromium's
    said(f"direct start: {' '.join(argv)}")                                  # what was run
    app, tree = APP.started(argv, env, work, "direct")                       # as a person starts it
    try:
        page = first_page(port, app, APP.READY_S)                            # a window, a message, or nothing
        if page is None:                                                     # it ended before any window
            time.sleep(1.0)                                                  # its children reaped
            tree.stop()                                                      # reading ends
            said(f"left running after the early end: {[tree.commands[p] for p in tree.alive()]}")
            ended_early(app, work)                                           # its words, raised
        if page["url"].startswith("data:"):                                  # the shell's own message
            message_page(port, app, tree, page, args)                        # recorded, raised
        page = APP.ready(port, app)                                          # the window's page ready
        resources = resources_of(tree)                                       # where it runs from
        said(f"it started: the page is ready; it runs from {resources.parent}")  # the mount or the extraction
        checked(port, app, tree, page, resources, env, args, want)           # the same checks as a package
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    APP.stand_in(work, SimpleNamespace(resources=resources, appdir=resources.parent))  # nothing of the mount leaked


def arguments(argv: list[str]):
    """The command line."""
    parser = argparse.ArgumentParser(prog="smoke_state.py")                  # the parser
    for name in ("--start", "--executable", "--resources", "--work", "--appdir", "--appimage", "--claude-dir",
                 "--shot", "--direct"):                                      # the paths
        parser.add_argument(name, type=Path)                                 # each a path
    parser.add_argument("--direct-arg", action="append", default=[])         # a word of the AppImage's runtime
    parser.add_argument("--expect-kind", required=True,
                        choices=(WORDS.ABSENT, WORDS.NOT_LOGGED_IN, WORDS.TOO_OLD))  # the three
    return parser.parse_args(argv)                                           # read


def main(argv: list[str]) -> int:
    """The state's run; 0 passed, 1 failed, 3 skipped, 4 no window (each with its line)."""
    args = arguments(argv)                                                   # read
    try:
        run_direct(args) if args.direct else run_state(args)                 # the one asked for
    except Skipped as skipped:                                               # the program does not start here
        said(f"SKIPPED: {skipped}")                                          # with its evidence
        return 3                                                             # not tried
    except NoWindow as none:                                                 # the direct start gave no window
        said(f"NO WINDOW: {none}")                                           # recorded
        return 4                                                             # what happened, not a crash
    except SmokeFailed as failure:                                           # the first that is not so
        said(f"FAILED: {failure}")                                           # said
        return 1                                                             # not passed
    said("passed")                                                           # all of it
    return 0                                                                 # passed


if __name__ == "__main__":                                                   # in a container only
    sys.exit(main(sys.argv[1:]))                                             # its exit code
