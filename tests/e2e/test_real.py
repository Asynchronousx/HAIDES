"""Gates 7 and 8a on real Claude Code sessions, on a person's go: at most four
sessions, in a throwaway folder, deleted afterwards, dialogs handled by `dialogs.py` (rules a, d, e).
Only with `--e2e --e2e-real`; the verifier never runs it.

    .venv/bin/python -m pytest -q --e2e --e2e-real tests/e2e/ -m real [--shots DIR]

Headless Chrome drives the real app with real key and mouse events; every action passes `interlock.RunGuard` first:
nothing is ever sent to a row, a pane or a panel this run did not start. Gate 7: a session started from the
new-session panel takes the session's keys typed in the pane while the list stays on screen. Gate 8a: a permission
prompt appears in that pane and the answer typed there (No) reaches it. R1: the session outlives its launch's pty
and its attach's pty, with the same process. Afterwards only this run's sessions are stopped and deleted.
"""
import asyncio                                                               # one loop for the app and Chrome
import json                                                                  # the report
import time                                                                  # deadlines
from pathlib import Path                                                     # folders

import pytest                                                                # the markers

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.dialogs import decide, dialog_open, highlighted, is_trust_dialog  # rules a, d, e
from tests.e2e.interlock import GuardedPerson, Refused, RunGuard             # nothing to a row not ours
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.real_app import RealApp, claude, listing, make_folder, real_environ  # the app; the run's calls

pytestmark = [pytest.mark.browser, pytest.mark.real]                         # --e2e and --e2e-real
FOLDER = Path.home() / ".cache" / "ade-stage3" / "R"                         # the throwaway folder (a new one)
SKY = "Reply with one word: the colour of a clear daytime sky, in lower case."  # one small request (gate 7)
TOUCH = "Use the Bash tool to run exactly this command and nothing else: touch probe.txt"  # gate 8a's prompt


class NeedsPerson(Exception):
    """Rule e: something the run may not answer; the screen is saved and the gate left open."""


async def until(check, timeout: float, pause: float = 0.5):
    """Call `check()` (sync or async) until it returns something truthy; that value, or TimeoutError."""
    end = time.monotonic() + timeout                                         # bounded
    while time.monotonic() < end:                                            # until the deadline
        value = check()                                                      # now
        value = await value if asyncio.iscoroutine(value) else value         # either kind
        if value:                                                            # holds
            return value                                                     # seen
        await asyncio.sleep(pause)                                           # a pause
    raise TimeoutError("waited too long")                                    # a failure, not a hang


def ours(app: RealApp, key: str) -> "dict | None":
    """This run's row as pushed now."""
    return next((r for r in app.state()["rows"] if r["key"] == key), None)   # by its key


async def start_from_panel(app: RealApp, person: AutoPerson, gp: GuardedPerson, report: dict) -> str:
    """Gate 7's start: the reserved chord unfolds, `n` opens the panel, the run's folder is typed, `haiku` and `low`
    are pressed, Enter starts; the trust dialog of that folder only is accepted (rule a). The new
    session's key."""
    await gp.reserved_chord("q", CTRL)                                       # no pty yet: nothing reaches a session
    await until(lambda: person.page.eval("!document.getElementById('bar').hidden"), 10)  # the list is shown
    await person.shot("real-01-list-shown")                                  # the person's sessions, untouched
    await gp.bar_key("n", "n")                                               # the key map's `n`
    await until(lambda: person.page.eval("!document.getElementById('panel').hidden"), 10)  # the panel
    if await person.page.eval("!document.querySelector('.other-folder').offsetParent"):  # open where none is known
        await gp.panel_click(".choice-fold[data-row=in]")                    # the folder's list
    await gp.panel_click(".other-folder")                                    # its field
    await gp.panel_type(str(FOLDER))                                         # the run's folder
    await person.page.key("Enter")                                           # taken: in the field, nothing starts
    await until(lambda: person.page.eval("!document.querySelector('.other-folder').offsetParent"), 10)  # closed
    await gp.panel_click(".choice-fold[data-row=model]")                     # the models and the efforts
    for row, value in (("model", "haiku"), ("effort", "low")):               # a real run's sessions are on Haiku
        await gp.panel_click(f".choice-inner[data-row={row}] .choice-btn[data-value={value}]")  # each pressed
    await person.shot("real-02-panel")                                       # what will be started, and where
    before = list(app.state()["rows"])                                       # who is listed before the launch
    await gp.panel_start()                                                   # Enter: `claude --bg` in the pane
    report["trust"] = await answer_launch(app, person, gp)                   # rule a, or nothing to answer
    gp.guard.launching = False                                               # the launch is over
    new = await until(lambda: gp.guard.adopt(before, app.state()["rows"]), 30)  # the new row of the folder
    if len(new) != 1:                                                        # several, or a stray one
        raise AssertionError(f"{len(new)} new sessions in the folder: {new}")  # never guessed
    key = new[0]                                                             # this run's session
    await until(lambda: (lambda t: t["kind"] == "attach" and t["alive"] and t["session"] == key)(app.state()["terminal"]), 30)
    report["started"] = list(gp.guard.started)                               # how many so far
    await person.dump("real-03-started-and-attached")                        # the session in the pane
    return key                                                               # selected and attached by the app


async def answer_launch(app: RealApp, person: AutoPerson, gp: GuardedPerson) -> str:
    """While this run's launch runs in the pane: its folder's trust dialog is accepted (rule a); any other dialog
    is left unanswered (rule e). Returns what was done."""
    done = "no dialog"                                                       # the folder may be trusted already
    shown = lambda: (lambda t: t["kind"] == "launch" and t["alive"])(app.state()["terminal"])  # the launch runs
    await until(shown, 30)                                                   # the backend read the list, then launched
    end = time.monotonic() + 120                                             # bounded
    while time.monotonic() < end:                                            # until the launch ends
        t = app.state()["terminal"]                                          # the pane
        if t["kind"] != "launch" or not t["alive"]:                          # ended (and attached, or not)
            return done                                                      # what was done
        screen = await person.screen()                                       # what the pane shows
        if done == "no dialog" and is_trust_dialog(screen, FOLDER, Path.home()):  # rule a: the run's own folder
            await person.dump("real-trust-before")                           # before
            for _ in range(3):                                               # the default may be «No, exit»
                if (highlighted(screen) or "").lower().startswith("yes"):    # Yes is selected
                    break                                                    # enough
                await gp.launch_key("ArrowDown")                             # moves the selection only
                await asyncio.sleep(0.6)                                     # drawn
                screen = await person.screen()                               # read again
            if not (highlighted(screen) or "").lower().startswith("yes"):    # never reached Yes: rule e
                await person.dump("real-trust-no-yes")                       # saved
                raise NeedsPerson("the trust dialog's Yes could not be selected")
            await gp.launch_key("Enter")                                     # confirm Yes, once
            done = "rule a: trusted the run's own folder"                    # said
            await asyncio.sleep(2)                                           # it redraws
            await person.dump("real-trust-after")                            # after
            continue                                                         # the launch goes on
        if dialog_open(screen):                                              # any other dialog at launch: rule e
            await person.dump("real-launch-dialog")                          # saved
            raise NeedsPerson("an unrecognised dialog at launch")            # left unanswered
        await asyncio.sleep(0.5)                                             # a pause
    raise TimeoutError("the launch did not end within 120 s")                # a failure, not a hang


async def step(person: AutoPerson, name: str, action, expect, report: dict, timeout: float = 15.0) -> bool:
    """One key typed into the session: run `action`, then wait until `expect(screen)` holds; saved and recorded either way."""
    await action()                                                           # through the interlock
    try:
        await until(lambda: _seen(person, expect), timeout)                  # its effect on the screen
        ok = True                                                            # it reached the session
    except TimeoutError:                                                     # no effect seen
        ok = False                                                           # said in the report
    await person.dump(f"real-7-{name}")                                      # evidence
    report.setdefault("keys", {})[name] = ok                                 # per key
    return ok                                                                # for the caller


async def _seen(person: AutoPerson, expect) -> "str | None":
    """The screen when `expect(screen)` holds, else None."""
    screen = await person.screen()                                           # now
    return screen if expect(screen) else None                                # seen or not


async def gate_7_keys(app: RealApp, person: AutoPerson, gp: GuardedPerson, key: str, report: dict) -> None:
    """The session's keys in the pane, each with an effect the screen shows; the list stays on screen."""
    await until(lambda: (ours(app, key) or {}).get("status") not in (None, "busy"), 60)  # ready for a prompt
    await until(lambda: person.page.eval("!window.__ade.state().terminal.card && !document.getElementById("
                                         "'session-tab').classList.contains('carded')"), 30)  # the page shows its pty:
    await gp.focus_terminal()                                                # under a card the widget takes no focus
                                                                             # ; no key, no click
    rows = lambda s: s.split("\n")                                           # the screen's rows
    await step(person, "text", lambda: gp.session_type("abc"), lambda s: "abc" in s, report)
    await step(person, "shift-enter", lambda: _keys(gp, ("Enter", SHIFT), "def"),
               lambda s: any("def" in r and "abc" not in r for r in rows(s)) and "abc" in s, report)
    await step(person, "up", lambda: _keys(gp, ("ArrowUp", 0), "X"), lambda s: any("abc" in r and "X" in r for r in rows(s)), report)
    await step(person, "down", lambda: _keys(gp, ("ArrowDown", 0), "Y"), lambda s: any("def" in r and "Y" in r for r in rows(s)), report)
    await step(person, "left", lambda: _keys(gp, ("ArrowLeft", 0), "L"), lambda s: any("defLY" in r for r in rows(s)), report)
    await step(person, "ctrl-c", lambda: gp.session_key("c", CTRL), lambda s: "abc" not in s and "def" not in s, report)
    await step(person, "paste", lambda: gp.session_paste("pasted words"), lambda s: "pasted words" in s, report)
    await step(person, "ctrl-c-2", lambda: gp.session_key("c", CTRL), lambda s: "pasted words" not in s, report)
    await toggles(person, gp, report)                                        # Ctrl+R, Esc, Ctrl+O, Shift+Tab
    for name, k in (("tab", ("Tab", 0)), ("ctrl-b", ("b", CTRL))):           # no visible effect at an idle prompt
        await gp.session_key(*k)                                             # sent through the interlock
        await person.dump(f"real-7-{name}")                                  # evidence
        report.setdefault("sent_no_visible_effect", []).append(name)         # said as such
    await step(person, "enter", lambda: _keys(gp, None, SKY, enter=True), lambda s: "blue" in s.lower(), report, 180)
    await until(lambda: (ours(app, key) or {}).get("status") == "idle", 120)  # its turn is over; a quick answer ends
    await settled(person)                                                    # before the list ever said busy: also drawn
    await step(person, "up-history", lambda: gp.session_key("ArrowUp"), lambda s: s.count("daytime") >= 2, report)
    await step(person, "ctrl-c-3", lambda: gp.session_key("c", CTRL), lambda s: s.count("daytime") <= 1, report)
    for name, k in (("pgup", ("PageUp", 0)), ("pgdn", ("PageDown", 0))):    # a short conversation may not scroll
        await gp.session_key(*k)                                             # sent through the interlock
        await person.dump(f"real-7-{name}")                                  # evidence
        report.setdefault("sent_no_visible_effect", []).append(name)         # said as such
    report["list_on_screen"] = await person.page.eval(
        "!document.getElementById('bar').hidden && document.querySelectorAll('#sessions .row').length > 0")
    await person.shot("real-7-list-stays-on-screen")                         # the list beside the pane


async def _keys(gp: GuardedPerson, key, text: str, enter: bool = False) -> None:
    """Optionally one key, then a text, then optionally Enter: each through the interlock."""
    if key is not None:                                                      # a key first
        await gp.session_key(*key)                                           # e.g. Shift+Enter
    await gp.session_type(text)                                              # the text
    if enter:                                                                # submitted
        await asyncio.sleep(0.4)                                             # not part of the text's burst
        await gp.session_key("Enter")                                        # a carriage return


async def toggles(person: AutoPerson, gp: GuardedPerson, report: dict) -> None:
    """Ctrl+O opens the transcript viewer and Esc closes it; Shift+Tab cycles the mode and is cycled back. (Ctrl+R
    is not typed: its dialog shows prompts of the person's other projects.)"""
    base = await settled(person)                                             # the idle screen, no passing hint
    await step(person, "ctrl-o", lambda: gp.session_key("o", CTRL), lambda s: s != base, report)  # the viewer
    await step(person, "esc-after-ctrl-o", lambda: gp.session_key("Escape"), lambda s: close_to(s, base), report)
    mode = lambda s: footer_mode(s)                                          # the footer's mode row
    first = mode(await settled(person))                                      # the mode as it was, settled
    if not first:                                                            # no indicator to come back to
        raise NeedsPerson("the footer shows no permission mode to cycle back to")
    await step(person, "shift-tab", lambda: gp.session_key("Tab", SHIFT), lambda s: mode(s) != first, report)
    for _ in range(6):                                                       # back to the person's mode
        screen = await settled(person)                                       # now, drawn
        if mode(screen) == first:                                            # restored
            break                                                            # enough
        if dialog_open(screen):                                              # a mode that asks first: rule e
            await person.dump("real-7-shift-tab-dialog")                     # saved, left unanswered
            raise NeedsPerson("a dialog opened while cycling the permission mode")
        await gp.session_key("Tab", SHIFT)                                   # the next mode
        await asyncio.sleep(0.8)                                             # drawn
    report["mode_restored"] = mode(await settled(person)) == first           # gate 8a needs the person's mode
    if not report["mode_restored"]:                                          # the mode could not be brought back
        raise NeedsPerson("Shift+Tab did not cycle back to the starting mode")  # stop before 8a


def close_to(a: str, b: str, rows: int = 2) -> bool:
    """Two screens that differ in at most `rows` rows (a dialog closed: the idle screen is back)."""
    x, y = a.split("\n"), b.split("\n")                                     # rows
    return len(x) == len(y) and sum(1 for p, q in zip(x, y) if p != q) <= rows  # nearly the same


async def gate_8a(app: RealApp, person: AutoPerson, gp: GuardedPerson, key: str, report: dict) -> None:
    """A permission prompt in the pane of the session started from the app; the answer typed there is No (rule d);
    the file it asked to create does not exist afterwards."""
    await _keys(gp, None, TOUCH, enter=True)                                 # the request that must ask
    row = await until(lambda: (lambda r: r if r and r.get("waiting_for") == "permission prompt" else None)(ours(app, key)), 180)
    screen = await until(lambda: _seen(person, dialog_open), 20)             # the dialog drawn in the pane
    await person.dump("real-8a-permission-prompt")                           # evidence
    rule, answer = decide(screen, row["waiting_for"], None, own=True)        # rules c, d, e: No expected
    report["8a_rule"] = rule                                                 # what was decided
    if answer != "no":                                                       # rule e: not recognised
        raise NeedsPerson(f"the permission prompt was not recognised (rule {rule}): left unanswered")
    await gp.session_key("Escape")                                           # No: Esc declines
    await until(lambda: (ours(app, key) or {}).get("waiting_for") is None, 60)  # the answer reached it
    await asyncio.sleep(2)                                                   # it redraws
    await person.dump("real-8a-after-no")                                    # evidence
    report["8a_file_absent"] = not (FOLDER / "probe.txt").exists()           # nothing was created


def pid_of(environ: dict, key: str) -> "int | None":
    """The session's process, as `claude agents` lists it now (None: listed with none; KeyError: gone)."""
    entry = next((e for e in listing(environ) if e.get("id") == key), None)  # None when it is gone
    return None if entry is None else entry.get("pid")                       # as written


async def survives_its_ptys(person: AutoPerson, environ: dict, key: str, pid: int, report: dict) -> None:
    """R1: the session started in the pane keeps its process after its launch pty was closed (by the selection
    that attached it) and after its attach pty was closed (the page closed)."""
    report["r1_pid_after_attach"] = pid_of(environ, key) == pid              # the launch pty is long closed
    await person.chrome.close_page(person.page)                              # the last page: the pty closes
    await asyncio.sleep(4)                                                   # the hangup has been handled
    report["r1_pid_after_page_closed"] = pid_of(environ, key) == pid         # same process, still running


def clean_up(environ: dict, guard: RunGuard, report: dict) -> None:
    """Stop and delete this run's sessions only (each checked against the list first), then check none is left."""
    for key in guard.started:                                                # only the run's
        rows = [{"key": e.get("id") or "", "cwd": e.get("cwd"), "kind": e.get("kind")} for e in listing(environ)]
        try:
            guard.check_row(rows, key)                                       # ours, in the folder, listed
        except Refused as error:                                             # gone already, or moved
            report.setdefault("cleanup", []).append(f"{key}: not stopped or deleted: {error}")
            continue                                                         # never acted on
        stop = claude(environ, guard.folder, "stop", key)                    # its process ends
        rm = claude(environ, guard.folder, "rm", key)                        # then it is deleted
        report.setdefault("cleanup", []).append(f"{key}: stop={stop.returncode} rm={rm.returncode} "
                                                f"{(rm.stderr or rm.stdout).strip()[:300]}")
    left = [e.get("id") for e in listing(environ) if e.get("id") in guard.started]  # still listed
    report["left_listed"] = left                                             # must be empty


def others(entries: "list[dict]") -> "dict[str, str]":
    """The person's sessions (every folder but the run's), by id or key, with their state only."""
    return {e.get("id") or f"sid:{e.get('sessionId')}": str(e.get("state")) for e in entries
            if e.get("cwd") != str(FOLDER)}                                  # id and state only


async def real_run(tmp_path: Path, evidence: Path, report: dict) -> None:
    """The whole run: the app, Chrome, gate 7, gate 8a, R1; the app and Chrome always end; then the clean-up."""
    environ = real_environ()                                                 # the real `claude` on the PATH
    report["claude_version"] = claude(environ, str(Path.home()), "--version").stdout.strip()  # the installed one
    make_folder(FOLDER, environ)                                             # a git repository with its ask rules
    report["others_before"] = others(listing(environ))                       # the person's sessions
    app, guard = RealApp(tmp_path / "app", environ), RunGuard(FOLDER)        # own folders; the run's rules
    person = AutoPerson(await app.start(), evidence, tmp_path / "chrome-profile")  # headless, its own profile
    gp = GuardedPerson(person, guard, app.state, lambda: app.state()["rows"])  # the interlock in front
    try:
        await person.start()                                                 # Chrome on the one-time code
        assert await person.wait_ready()                                     # the first state drawn
        key = await start_from_panel(app, person, gp, report)                # gate 7's start
        pid = await until(lambda: (ours(app, key) or {}).get("pid"), 30)     # its process, once the list shows it
                                                                             # (run 4: listed with no pid at first)
        await gate_7_keys(app, person, gp, key, report)                      # the session's keys
        await gate_8a(app, person, gp, key, report)                          # a permission prompt, answered No
        await survives_its_ptys(person, environ, key, pid, report)           # R1
    except (NeedsPerson, Refused, TimeoutError) as error:                    # said, never worked around
        report["stopped"] = f"{type(error).__name__}: {error}"               # the gate left open
        await person.dump("real-stopped")                                    # what the screen showed
    finally:
        await person.stop()                                                  # Chrome ends
        await app.stop()                                                     # the backend ends; no session stopped
        clean_up(environ, guard, report)                                     # only the run's
        report["others_after"] = others(listing(environ))                    # compared by id and state
        before, after = report["others_before"], report["others_after"]      # the person's sessions
        report["others_changed"] = {k: [before.get(k), after.get(k)] for k in set(before) | set(after)
                                    if before.get(k) != after.get(k)}        # their own work may move them


def test_gates_7_and_8a_on_real_sessions(tmp_path, request):
    """Gate 7 (the session's keys reach a real session while the list stays on screen), gate 8a (a permission
    prompt appears in the pane of a session started from the app and the answer typed there reaches it), R1 (a
    launch survives its pane), with this run's sessions deleted afterwards."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # screenshots and dumps
    report: dict = {}                                                        # what was seen
    asyncio.run(real_run(tmp_path, evidence, report))                        # one run
    evidence.mkdir(parents=True, exist_ok=True)                              # beside the screenshots
    (evidence / "real-report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    assert "stopped" not in report, report["stopped"]                        # no gate left open
    assert report["keys"] and all(report["keys"].values()), report["keys"]   # each key's effect was seen
    assert report["list_on_screen"] and report["mode_restored"]              # gate 7
    assert report["8a_rule"] == "d" and report["8a_file_absent"]             # gate 8a
    assert report["r1_pid_after_attach"] and report["r1_pid_after_page_closed"]  # R1
    assert report["left_listed"] == [] and len(report["started"]) <= 4       # cleaned up; inside the cap


def footer_mode(screen: str) -> str:
    """The permission mode's indicator among the screen's last six rows (2.1.323: `⏵⏵ auto mode on (shift+tab to
    cycle) · …`), cut at its `(`; "" when none is shown (the Manual mode may show none)."""
    rows = [r.strip() for r in screen.split("\n")[-6:]]                     # the footer's rows
    named = [r.split("(")[0].strip() for r in rows if "shift+tab to cycle" in r.lower()]  # the indicator
    return named[0] if named else ""                                         # what is compared


async def settled(person: AutoPerson, timeout: float = 15.0) -> str:
    """The screen once it stops changing for a second and shows no passing hint (run 3: «Press Ctrl-C again to
    detach» replaces the footer for a moment after a Ctrl+C)."""
    end, last = time.monotonic() + timeout, None                             # bounded; the previous read
    while time.monotonic() < end:                                            # until the deadline
        screen = await person.screen()                                       # now
        if screen == last and "again to detach" not in screen:               # the same as a second ago, no hint
            return screen                                                    # settled
        last = screen                                                        # compared next time
        await asyncio.sleep(1.0)                                             # a second
    raise TimeoutError("the screen did not settle")                          # a failure, not a hang
