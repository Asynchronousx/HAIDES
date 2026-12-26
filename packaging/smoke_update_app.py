"""The update's proofs, run where the app runs: started by `packaging/smoke_update.py`
in a throwaway container of a smoke image (its non-root user, `--network none`), or once on this host under FUSE (`--host`:
no extract-and-run, PATH `/usr/bin`, every host name but the loopback unresolvable, the AppImage mounts read before and
after, one left behind unmounted and said). `smoke_app.py` is loaded by its path (the emptied environment, the page
driven through Chromium's debugging port given on THIS command line, every pid recorded and checked gone); the feed is
served on the loopback by this interpreter, in a thread, each request's line and headers kept; the page's bridge is
called as the page would call it. Proofs:
- `appimage`: N (the AppImage FILE, copied into the run's own folder) offers N+1 and answers `installed`; N goes
  on with the same processes (on the host its FUSE mount live), the file it runs from holds N+1 and
  nothing is beside it; asked again `installed`, nothing fetched; N closed; THE SAME PATH started again: one app, N+1's
  version, ready, its verdict read, its stand-in SHELL given neither AppImage folder, `NoNewPrivs` 0, its check `none`.
- `altered`: one byte changed, the checksum not: `error`; the file unchanged, nothing beside it, N still runs.
- `hang`: a feed that accepts and never answers: `error` within the bound (30 s), timed.
- `nofeed`: a normal AppImage: `off`; Chromium's net log names only the loopback.
- `system`: an installed deb or rpm: `available`, then `--expect` (`error` for a placeholder page, or `page`); nothing
  downloaded, no process that asks for root, the app still runs.
Exit code 1 at the first check that is not so, with one line saying what.
"""
from __future__ import annotations

import argparse                                                              # the command line
import asyncio                                                               # the debugging port's socket
import functools                                                             # the feed's handler, bound to its folder
import hashlib                                                               # the files' checksums
import http.server                                                           # the feed
import importlib.util                                                        # smoke_app.py, by its path
import json                                                                  # the answers, the feed's log
import os                                                                    # /proc, the folders
import re                                                                    # the net log's addresses
import shutil                                                                # the AppImage's copy
import subprocess                                                            # fusermount
import sys                                                                   # the command line
import threading                                                             # the feed, beside the checks
import time                                                                  # the bounds
from pathlib import Path                                                     # the tree
from types import SimpleNamespace                                            # smoke_app's arguments


def _smoke_app():
    """`packaging/smoke_app.py`, loaded from its file beside this one (packaging/ is no package)."""
    spec = importlib.util.spec_from_file_location("smoke_app", Path(__file__).resolve().parent / "smoke_app.py")
    loaded = importlib.util.module_from_spec(spec)                           # not run yet
    spec.loader.exec_module(loaded)                                          # its names defined (and proc_tree's)
    return loaded                                                            # folders, ready, close, started…


S = _smoke_app()                                                             # loaded once
SmokeFailed, said, Tree, stat_of, command_of = S.SmokeFailed, S.said, S.Tree, S.stat_of, S.command_of  # as if here
SLUG = "haides"                                                              # the executable's name (the slug)
SWITCHES = ["--ozone-platform=headless", "--disable-gpu"]                    # no display, on this command line only
NO_NAMES = "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"        # the host run: nothing resolves
BOUND_S = 60.0                                                               # a call of the bridge, an app's end
CHECK = "window.adeHost.checkForUpdates((e) => (window.__ev = window.__ev || []).push(e)).then((a) => JSON.stringify(a))"
INSTALL = "window.adeHost.installUpdate().then((a) => JSON.stringify(a))"   # the bridge's second call
STAGING = "x-user-staging-id"                                                # the header no request may carry
ROOT_TOOLS = {"pkexec", "sudo", "gksudo", "kdesudo", "beesu", "dpkg", "apt", "apt-get", "dnf", "yum", "zypper", "rpm"}
NO_PAGE = "this build names no release page to open"                        # shell/words.js, written out


class Feed:
    """The feed on the loopback, in a thread of this process: the folder served (or every request held unanswered),
    every request's line and headers kept."""

    def __init__(self, root: "Path | None", port: int, hang: bool = False):
        """Serve `root` on 127.0.0.1:`port`; with `hang`, accept and never answer."""
        self.log: list[dict] = []                                            # every request
        feed = self                                                          # for the handlers

        class Serve(http.server.SimpleHTTPRequestHandler):                   # the files, whole (no ranges asked)
            def log_message(self, *a):                                       # no line on standard error
                pass                                                         # kept in `log` instead

            def send_head(self):                                             # each request, before its answer
                feed.log.append({"line": self.requestline, "headers": dict(self.headers.items())})  # kept
                return super().send_head()                                   # then served

        class Hold(http.server.BaseHTTPRequestHandler):                      # accepted, never answered
            def handle(self):                                                # the connection
                feed.log.append({"line": "(held: accepted, never answered)", "headers": {}})  # kept
                time.sleep(600)                                              # longer than any bound here

        handler = Hold if hang else functools.partial(Serve, directory=str(root))  # which one
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)  # the loopback only
        self.server.daemon_threads = True                                    # a held request ends with the process
        threading.Thread(target=self.server.serve_forever, daemon=True).start()  # serving

    def report(self, what: str) -> list[dict]:
        """Every request so far, said; none may carry the per-installation header."""
        for entry in self.log:                                               # each one
            said(f"feed saw ({what}): {entry['line']} · headers {sorted(entry['headers'])}")  # its line, its headers
        if any(STAGING in {k.lower() for k in e["headers"]} for e in self.log):  # an id of the installation
            raise SmokeFailed(f"a request carried {STAGING}")                # never
        return self.log                                                      # for the proof


def sha256(path: Path) -> str:
    """A file's SHA-256, in hex."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()               # read whole (once per proof)


def evaluate(page: dict, expression: str, bound: float = BOUND_S):
    """One expression in the page, its promise awaited, its value returned (JSON text answers parsed)."""
    params = {"expression": expression, "awaitPromise": True, "returnByValue": True}  # as the page's own call
    answer = asyncio.run(asyncio.wait_for(S._cdp(page["webSocketDebuggerUrl"], "Runtime.evaluate", params), bound))
    value = answer.get("result", {}).get("result", {}).get("value")          # its value
    return json.loads(value) if isinstance(value, str) and value.startswith("{") else value  # an answer of the bridge


def environ_of(pid: str) -> dict:
    """A process's environment ({} when it is gone or not this account's)."""
    try:
        raw = Path(f"/proc/{pid}/environ").read_bytes()                      # NUL-separated
    except OSError:                                                          # gone
        return {}                                                            # nothing
    return dict(item.split("=", 1) for item in raw.decode(errors="replace").split("\0") if "=" in item)


def ours(marker: str) -> dict[str, str]:
    """Every process of this run: one whose environment holds the run's runtime folder (nothing else on the machine
    has it), and every descendant of one (Chromium makes its processes non-dumpable: their environment cannot be read,
    their command line can): pid → command line."""
    stats = {pid: stat_of(pid) for pid in os.listdir("/proc") if pid.isdigit()}  # every process now
    alive = {pid: st for pid, st in stats.items() if st and st[2] != "Z"}     # running, no zombie
    found = {pid for pid in alive if environ_of(pid).get("XDG_RUNTIME_DIR") == marker}  # marked
    for _ in range(10):                                                      # a few generations down
        found |= {pid for pid, st in alive.items() if st[0] in found}        # a child of one of them
    return {pid: command_of(pid) for pid in found}                           # read by the proof


def mains(marker: str, exclude=()) -> list[str]:
    """The Electron main processes of this run (the executable named by the slug, no `--type=`, not the backend)."""
    return sorted(pid for pid, cmd in ours(marker).items() if pid not in exclude and cmd
                  and Path(cmd.split()[0]).name == SLUG and "/resources/" not in cmd.split()[0] and "--type=" not in cmd)


def no_new_privs(pid: str) -> str:
    """A process's `NoNewPrivs` flag (a set-user-id program, such as FUSE's `fusermount`, gains nothing under it)."""
    try:
        return next(line.split()[1] for line in Path(f"/proc/{pid}/status").read_text().splitlines()
                    if line.startswith("NoNewPrivs:"))                       # 0 or 1
    except (OSError, StopIteration):                                         # gone, or not said
        return "?"                                                           # unknown


def appdir_of(main: str) -> str:
    """An Electron main's AppImage folder: the folder of its executable, from its command line (readable where its
    environment and its `exe` link are not)."""
    return str(Path(command_of(main).split()[0]).parent)                     # `<APPDIR>/<slug>`


def appimage_mounts() -> list[str]:
    """The AppImage mounts now (`/proc/mounts`: a FUSE mount at a `.mount_` folder)."""
    lines = Path("/proc/mounts").read_text().splitlines()                    # every mount
    return sorted(line.split()[1] for line in lines if ".mount_" in line.split()[1] and "fuse" in line.split()[2])


def shell_blocks(work: Path) -> list[list[str]]:
    """What the stand-in SHELL wrote, one block per start (its four variables)."""
    lines = (work / "shell-saw").read_text().splitlines() if (work / "shell-saw").exists() else []  # appended
    blocks: list[list[str]] = []                                             # one per start
    for line in lines:                                                       # in order
        if line == "start":                                                  # a new start
            blocks.append([])                                                # its block
        elif blocks:                                                         # one of its variables
            blocks[-1].append(line)                                          # kept
    return blocks                                                            # read by the proof


def environment(work: Path, args) -> dict:
    """The app's emptied environment (`smoke_app.folders`), with TMPDIR of the run's own; in a container the
    AppImage's extract-and-run (no FUSE there; N+1 inherits it); on the host a PATH of /usr/bin."""
    env = S.folders(work, SimpleNamespace(appdir=None, appimage=None))      # HOME, XDG, PATH, the stand-in SHELL
    tmp = temp_of(args, work)                                                # the run's own temporary folder
    tmp.mkdir(parents=True, exist_ok=True)                                   # the runtime's folders go there
    env["TMPDIR"] = str(tmp)                                                 # extracted or mounted under the run's
    if args.host:                                                            # the person's case: FUSE
        env["PATH"] = "/usr/bin"                                             # nothing else
    else:                                                                    # a container: no FUSE
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"                                # the runtime extracts and runs
    return env                                                               # explicit, nothing inherited


def temp_of(args, work: Path) -> Path:
    """The run's TMPDIR: `--tmp` when given (a short path: Chromium's singleton socket lives there, and a socket's path
    has at most 107 bytes), else `<work>/tmp`."""
    return Path(args.tmp) if args.tmp else work / "tmp"                      # given by the host's driver


def switches(args, port: int, *more: str) -> list[str]:
    """Chromium's switches on this command line: no display, the debugging port, the host run's name block."""
    return [*SWITCHES, *([NO_NAMES] if args.host else []), f"--remote-debugging-port={port}", *more]


def copied_app(args, work: Path) -> Path:
    """N's AppImage FILE copied into a folder of the run's own (this user may replace it), runnable."""
    apps = work / "apps"                                                     # the run's own
    apps.mkdir(parents=True, exist_ok=True)                                  # made
    target = apps / Path(args.app).name                                      # the same name (it holds a version)
    shutil.copyfile(args.app, target)                                        # a copy of 150 MB
    target.chmod(0o755)                                                      # runnable
    return target                                                            # started from here


def start_app(argv: list[str], env: dict, work: Path, name: str):
    """The app started, its page `ready`; a FUSE refusal or a refused sandbox said in its own line."""
    app, tree = S.started(argv, env, work, name)                             # its process and tree
    try:
        return app, tree, S.ready(port_of(argv), app)                        # with the page's target
    except SmokeFailed:                                                      # it ended before its page
        err = (work / f"{name}.err").read_text(errors="replace")             # its standard error
        fuse = [line for line in err.splitlines() if "fuse" in line.lower()][:2]  # the runtime's own words
        if fuse:                                                             # FUSE refused here
            raise SmokeFailed(f"FUSE refused in the emptied environment: {fuse}") from None
        S.refused_at_start(app, work, name)                                  # a refused sandbox, in its words
        raise                                                                # else as it was


def port_of(argv: list[str]) -> int:
    """The debugging port given on the command line."""
    return int(next(a for a in argv if a.startswith("--remote-debugging-port=")).split("=", 1)[1])


def shut(app, tree, port: int, page: dict, what: str) -> None:
    """The window closed through the browser's socket, as a person closes it; exit code 0; nothing it started left."""
    S.close(port, page)                                                      # closed
    S.ended(app, tree, what, 0)                                              # code 0, every recorded pid gone


def leftovers(marker: str, mounts: list[str], args, work: Path) -> None:
    """Nothing of this run still runs; on the host, no AppImage mount of the run's own left (one is unmounted, said)."""
    left = ours(marker)                                                      # by its runtime folder
    if left:                                                                 # something survived
        raise SmokeFailed(f"left running: {sorted(left.values())[:3]}")      # said
    if not args.host:                                                        # a container: no FUSE
        return                                                               # nothing mounted
    after = appimage_mounts()                                                # now
    ours_left = [m for m in after if m not in mounts and m.startswith(f"{temp_of(args, work)}/")]  # the run's own
    for mount in ours_left:                                                  # each one left behind
        done = subprocess.run(["fusermount", "-u", mount], capture_output=True, text=True, check=False)
        said(f"an AppImage mount was left behind and unmounted: {mount} (fusermount -u: {done.returncode})")
    others = [m for m in after if m not in mounts and m not in ours_left]    # appeared, not the run's
    said(f"AppImage mounts: {len(mounts)} before, {len(after)} after; the run's own left: {len(ours_left)}; "
         f"other new ones (not touched): {len(others)}")                     # recorded
    if ours_left:                                                            # a fault, even repaired
        raise SmokeFailed(f"{len(ours_left)} AppImage mount(s) of the run were left behind")


def offered(page: dict, version: str, only_page: bool = False) -> None:
    """The page's check answers `available` with N+1's version, and that its install would open a page, `only_page`."""
    answer, more = evaluate(page, CHECK), {"page": True} if only_page else {}  # the bridge's first call; what it adds
    if answer != {"state": "available", "version": version, **more}:         # anything else
        raise SmokeFailed(f"checkForUpdates() answered {answer}")            # said
    said(f"checkForUpdates() answered {answer}")                             # said


def old_app(app, tree, page, target: Path, args, work: Path, marker: str) -> dict:
    """N offers N+1 and answers `installed`; N goes on with the same processes, its mount live, its page ready; the
    file it runs from holds N+1, nothing beside it; asked again, `installed`, and nothing fetched; then closed."""
    found = mains(marker)                                                    # N's Electron main
    if len(found) != 1:                                                      # none or more
        raise SmokeFailed(f"{len(found)} Electron main processes before the update")
    appdir, blocks, nnp = appdir_of(found[0]), len(shell_blocks(work)), no_new_privs(found[0])  # N's facts
    offered(page, args.version)                                              # available
    before, mounted = set(ours(marker)), [m for m in appimage_mounts() if m == appdir]  # N's processes; its mount
    answer = evaluate(page, INSTALL, 180)                                    # downloaded, replaced
    want = {"state": "installed", "version": args.version}                   # and nothing else done
    gone = sorted(before - set(ours(marker)))                                # a process of N ended meanwhile
    still = [m for m in appimage_mounts() if m == appdir]                    # its mount, after the rename
    state = evaluate(page, "document.documentElement.dataset.state")         # N still answers
    if answer != want or gone or app.poll() is not None or state != "ready" or still != mounted or (args.host and not still):
        raise SmokeFailed(f"installUpdate() answered {answer}; ended meanwhile {gone}; page {state!r}; mount {still}")
    beside = sorted(os.listdir(target.parent))                               # the folder
    if sha256(target) != sha256(Path(args.next)) or beside != [target.name]:  # not N+1's bytes, or a file left
        raise SmokeFailed(f"the file N runs from holds N+1: {sha256(target) == sha256(Path(args.next))}; beside {beside}")
    said(f"installUpdate() answered {answer}; N goes on: all {len(before)} of its processes alive, its page {state}, "
         f"{'its FUSE mount live: ' + str(bool(still)) if args.host else 'extract-and-run'}; the file it runs from has "
         f"N+1's checksum, nothing beside it")                               # said
    again, second = evaluate(page, CHECK), evaluate(page, INSTALL)           # asked again, pressed again
    if again != want or second != want:                                      # offered twice, or installed twice
        raise SmokeFailed(f"after the install: checkForUpdates() {again}, installUpdate() {second}")
    said(f"asked again: checkForUpdates() {again}, installUpdate() {second}")  # nothing fetched: the feed says
    shut(app, tree, port_of(app.args), page, "N closed the normal way")       # exit 0, every recorded pid gone
    return {"appdir": appdir, "blocks": blocks, "nnp": nnp}                  # for N+1's part


def new_app(args, work: Path, env: dict, marker: str, old: dict, target: Path) -> None:
    """THE SAME PATH started again with the same folders: one app, N+1's version, ready, its verdict, its stand-in
    SHELL clean, its check `none`, its `NoNewPrivs` 0; closed, nothing left."""
    port = S.free_port()                                                     # its debugging port
    app, tree, page = start_app([str(target), *switches(args, port)], env, work, "n1")  # as the person starts it
    try:
        found = mains(marker)                                                # its Electron main
        agent = (S.get_json(port, "/json/version") or {}).get("User-Agent", "")  # Electron names the app's version
        if len(found) != 1 or f"/{args.version} " not in agent:              # not one app, or not N+1
            raise SmokeFailed(f"{len(found)} apps; the version in the browser's agent: {args.version in agent}")
        appdir = appdir_of(found[0])                                         # N+1's own folder
        S.verdict(Path(appdir) / "resources", env)                           # its backend answers
        blocks = shell_blocks(work)[old["blocks"]:]                          # N+1's backend's starts of the SHELL
        dirty = [line for b in blocks for line in b if any(f in line for f in (old["appdir"], appdir) if f)]
        answer = evaluate(page, CHECK)                                       # the newest
        if not blocks or dirty or answer != {"state": "none"}:               # never ran, given a folder, or offered
            raise SmokeFailed(f"N+1: SHELL starts {len(blocks)}, named a folder {dirty[:1]}; check {answer}")
        said(f"the same path started again: one app, version {args.version}, the same data folder, ready; its stand-in "
             f"SHELL named neither folder ({blocks[0]}); checkForUpdates() {answer}; NoNewPrivs: its runtime "
             f"{no_new_privs(str(app.pid))}, its Electron {no_new_privs(found[0])} (N's was {old['nnp']})")
        shut(app, tree, port, page, "N+1 closed")                            # exit 0, every recorded pid gone
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind


def proof_appimage(args, work: Path) -> None:
    """N finds, offers and installs N+1 and goes on; the same path started again runs N+1, which finds nothing newer."""
    feed, mounts = Feed(Path(args.feed), args.port), appimage_mounts()       # the feed; the mounts before
    target, env = copied_app(args, work), environment(work, args)            # N's file; the emptied environment
    marker, port = env["XDG_RUNTIME_DIR"], S.free_port()                     # the run's mark; the debugging port
    app, tree, page = start_app([str(target), *switches(args, port)], env, work, "n")  # N
    try:
        old = old_app(app, tree, page, target, args, work, marker)           # offered, installed, going on, closed
    except SmokeFailed:                                                      # what N said last, for the reader
        said(f"N's standard error, its end: {(work / 'n.err').read_text(errors='replace').splitlines()[-8:]}")
        raise                                                                # as it was
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    new_app(args, work, env, marker, old, target)                            # N+1, from the same path
    lines = [e["line"].split()[1].split("?")[0] for e in feed.report("the AppImage proof")]  # what was asked
    check, new = "/latest-linux.yml", f"/{Path(args.next).name}"             # the feed's two files
    # N: the page's own check (its update line asks once a page's life), this proof's check, the
    # download, this proof's check again; N+1: the page's own, this proof's. A page that is loaded again (a file
    # of it failed) is a new page life and asks once more: a run that fails here with ONE more check
    # is run again before it is read as a fault.
    if lines != [check, check, new, check, check, check]:                    # exactly these, in this order
        raise SmokeFailed(f"the feed saw {lines}")                           # said
    leftovers(marker, mounts, args, work)                                    # nothing left


def proof_altered(args, work: Path) -> None:
    """A feed whose AppImage differs by one byte from its checksum: the install refused, N whole and running."""
    feed, target, env = Feed(Path(args.feed), args.port), copied_app(args, work), environment(work, args)
    before, marker, port = sha256(target), env["XDG_RUNTIME_DIR"], S.free_port()  # N's bytes
    app, tree, page = start_app([str(target), *switches(args, port)], env, work, "n")  # N
    try:
        offered(page, args.version)                                          # available
        answer = evaluate(page, INSTALL, 180)                                # downloaded, refused
        want = {"state": "error", "error": "the new version could not be downloaded; nothing was changed"}
        if answer != want:                                                   # the shell's words
            raise SmokeFailed(f"installUpdate() answered {answer}")          # said
        state = evaluate(page, "document.documentElement.dataset.state")     # N still drawn
        beside = sorted(os.listdir(target.parent))                           # nothing left beside it
        if sha256(target) != before or beside != [target.name] or app.poll() is not None or state != "ready":
            raise SmokeFailed(f"after the refusal: unchanged {sha256(target) == before}, beside {beside}, "
                              f"running {app.poll() is None}, page {state!r}")
        said(f"installUpdate() answered {answer}; the file unchanged, nothing beside it, N runs, its page {state}")
        shut(app, tree, port, page, "closing N after the refused update")    # closed
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    feed.report("the altered proof")                                         # what was asked
    leftovers(marker, [], args, work)                                        # nothing left


def proof_hang(args, work: Path) -> None:
    """A feed that accepts and never answers: the check answers `error` within its bound."""
    feed, target, env = Feed(None, args.port, hang=True), copied_app(args, work), environment(work, args)
    marker, port = env["XDG_RUNTIME_DIR"], S.free_port()                     # the run's mark; the port
    app, tree, page = start_app([str(target), *switches(args, port)], env, work, "n")  # N
    try:
        start = time.monotonic()                                             # timed
        answer = evaluate(page, CHECK, 120)                                  # held by the feed
        seconds = time.monotonic() - start                                   # how long
        if answer != {"state": "error", "error": "the release feed did not answer within 30 s"} or not 25 <= seconds <= 45:
            raise SmokeFailed(f"checkForUpdates() answered {answer} after {seconds:.1f} s")
        said(f"checkForUpdates() answered {answer} after {seconds:.1f} s")   # said
        shut(app, tree, port, page, "closing N after the held check")        # closed
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    feed.report("the held feed")                                             # what was asked
    leftovers(marker, [], args, work)                                        # nothing left


def proof_nofeed(args, work: Path) -> None:
    """A normal AppImage: the check answers `off`; the net log holds no address but the backend's own."""
    target, env = copied_app(args, work), environment(work, args)            # the normal build's file
    marker, port, netlog = env["XDG_RUNTIME_DIR"], S.free_port(), work / "netlog.json"  # the log of the run's own
    app, tree, page = start_app([str(target), *switches(args, port, f"--log-net-log={netlog}")], env, work, "n")
    try:
        answer = evaluate(page, CHECK)                                       # no feed in this build
        if answer != {"state": "off"}:                                       # anything else
            raise SmokeFailed(f"checkForUpdates() answered {answer}")
        backend = page["url"].split("/")[2]                                  # 127.0.0.1:<port>, never printed whole
        shut(app, tree, port, page, "closing the normal AppImage")           # the log written at the end
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    text = netlog.read_text(errors="replace")                                # Chromium's own log
    addresses = re.findall(r'"(?:url|origin)":"((?:https?|wss?)://[^"/]+)', text)  # every network address it names
    names = re.findall(r'"host":"([^"]+)"', text)                            # every host it looked up or reached
    hosts = {a.split("://", 1)[1] for a in addresses} | {re.sub(r"^[a-z]+://", "", n).split("/")[0] for n in names}
    outside = sorted(h for h in hosts if h != backend and h.split(":")[0] != "127.0.0.1")  # anything else
    if outside or not addresses:                                             # a request out, or no log at all
        raise SmokeFailed(f"the net log names {outside or 'no address at all'}")
    said(f"checkForUpdates() answered {answer}; the net log ({len(text)} bytes, {len(addresses)} addresses) names only "
         f"the loopback: {sorted('<the backend>' if h == backend else h for h in hosts)}")  # its port not said
    leftovers(marker, [], args, work)                                        # nothing left


def proof_system(args, work: Path) -> None:
    """An installed deb or rpm: offered; the install answers as `--expect` says, downloads nothing, starts nothing
    that asks for root, and the app goes on; closed."""
    feed, env = Feed(Path(args.feed), args.port), environment(work, args)    # the feed; the emptied environment
    marker, port = env["XDG_RUNTIME_DIR"], S.free_port()                     # the run's mark; the port
    app, tree, page = start_app([args.app, *switches(args, port)], env, work, "n")  # /usr/bin/<slug>
    try:
        offered(page, args.version, only_page=True)                          # available, and only its page is opened
        answer = evaluate(page, INSTALL)                                     # the page path
        want = {"state": "error", "error": NO_PAGE} if args.expect == "error" else {"state": "page", "url": args.page}
        if answer != want:                                                   # anything else
            raise SmokeFailed(f"installUpdate() answered {answer}")
        time.sleep(3.0)                                                      # the opener runs, or fails
        seen = {**tree.commands, **ours(marker)}                             # every command of the run
        asking = [c for c in seen.values() if c and Path(c.split()[0]).name in ROOT_TOOLS]  # a privilege or a package tool
        state = evaluate(page, "document.documentElement.dataset.state")     # the app still drawn
        if asking or app.poll() is not None or state != "ready":             # root asked, or the app gone
            raise SmokeFailed(f"after the install: root tools {asking}, running {app.poll() is None}, page {state!r}")
        openers = sorted({c[:80] for c in seen.values() if "xdg-open" in c or "gio" in c.split()[:1]})  # the opener
        said(f"installUpdate() answered {answer}; no process asking for root among {len(seen)}; the app runs; "
             f"the opener's processes: {openers or 'none'}")                 # what it did
        shut(app, tree, port, page, "closing the installed app")             # closed
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    lines = [e["line"].split()[1].split("?")[0] for e in feed.report("the system package")]  # what was asked
    if lines != ["/latest-linux.yml", "/latest-linux.yml"]:                  # the page's own check (its update line,
        # once a page's life) and this proof's; nothing downloaded
        raise SmokeFailed(f"the feed saw {lines}")                           # said
    leftovers(marker, [], args, work)                                        # nothing left


PROOFS = {"appimage": proof_appimage, "altered": proof_altered, "hang": proof_hang, "nofeed": proof_nofeed,
          "system": proof_system}                                            # by name


def main(argv: list[str]) -> int:
    """One proof; exit code 1 at the first check that is not so."""
    parser = argparse.ArgumentParser(prog="smoke_update_app.py")             # the command line
    parser.add_argument("proof", choices=sorted(PROOFS))                     # which one
    parser.add_argument("--app", required=True)                              # N's AppImage, or the installed command
    parser.add_argument("--feed"), parser.add_argument("--next")             # the feed's folder; N+1's AppImage
    parser.add_argument("--port", type=int, default=0)                       # the feed's port (built into N)
    parser.add_argument("--version", default="")                             # N+1's version
    parser.add_argument("--expect", choices=["error", "page"], default="error")  # a system package's answer
    parser.add_argument("--page", default="")                                # the release page expected
    parser.add_argument("--work", type=Path, default=Path("/tmp/smoke"))     # the run's own folder
    parser.add_argument("--tmp", default="")                                 # its TMPDIR, when not under it
    parser.add_argument("--host", action="store_true")                       # the one run on the host
    args = parser.parse_args(argv)                                           # read
    try:
        PROOFS[args.proof](args, args.work)                                  # the proof
    except SmokeFailed as failure:                                           # the first that is not so
        said(f"FAILED: {failure}")                                           # said
        return 1                                                             # not passed
    except Exception as error:                                               # a fault of the proof itself
        said(f"FAILED: {type(error).__name__}: {str(error)[:300]}")          # said, not a stack
        return 1                                                             # not passed
    said(f"{args.proof}: passed")                                            # all of it
    return 0                                                                 # passed


if __name__ == "__main__":                                                   # in a container, or on the host
    raise SystemExit(main(sys.argv[1:]))                                     # its exit code
