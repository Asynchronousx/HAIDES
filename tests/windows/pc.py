"""`python -m tests.windows.pc <report>`: the checks for a person's own PC, in two parts, and one file with the answers.

1. The checks of the app's own parts (`real_*.py`), as on any machine.
2. The Claude Code that is installed and signed in there, through the app's own terminal: the person is asked first.
   One session of its own is started and asked for one word; it is attached, typed in, closed, attached twice at once,
   stopped, woken by an attach, and removed at the end.

It signs in to nothing, changes no setting, and stops no session and no program that is not its own. The report holds
measures and the sentences of these files: no name, no folder, no text of a session.
"""
from __future__ import annotations

import asyncio                                                               # the terminal is told on a loop
import contextlib                                                            # a folder that is not empty
import json                                                                  # the list of sessions
import os                                                                    # who and where: what is taken out
import re                                                                    # what is looked for in the output
import subprocess                                                            # each file of checks; the trust question
import sys                                                                   # this interpreter, the arguments
import tempfile                                                              # where the checks write
import time                                                                  # how long each thing takes
from pathlib import Path                                                     # the report, the session's folder

from ade.adapters.claude.cli import EXECUTABLE                               # its name
from ade.adapters.windows import run                                         # a program run once, and found
from ade.adapters.windows.env import WinEnv                                  # what the app gives its programs
from ade.adapters.windows.pty_bridge import WinPty                           # the app's own terminal
from tests.windows.__main__ import FILE_S, HERE, LINE, ROOT                  # how a file of checks is run
from tests.windows.processes import running                                  # who runs on this PC

PROMPT = "Reply with the single word hello"                                  # all that Claude is asked
STEP_S = 300                                                                 # for one step of the second part, at most
ASKED = re.compile(rb"\x1b\]7501;\?(?:\x07|\x1b\\)|\x1b\[c")                 # its two questions to a terminal
STATES = b"\x1b]7501;?:states=idle,working,done,blocked,error:kinds=permission,question,auth\x1b\\"  # the app's answer
IS = b"\x1b[?62;4;22c"                                                       # what a terminal says it is
WORDS = ("Attaching", "Starting background service", "Waking session", "Session opened in another window")  # looked for
FIRST = "\nPart 1 of 2: the app's own parts, one to three minutes. You need not do anything; leave this window open.\n"
SECOND = """
Part 2 of 2: Claude Code on this PC, about two minutes. A new session is started and asked for one word. It is opened,
closed and opened again, and removed at the end. Your own sessions are not touched.
Press Enter to go on, or type  no  and press Enter to leave this part out: """
TRUST = """
Claude Code asks once whether it may work in the folder of this check. It opens now, in this window.
Answer yes. Then type  /exit  and press Enter: the check goes on by itself.
"""


class Report:
    """The answers, one row each, and what was measured; every line cleaned when it is added."""

    def __init__(self, path: Path):
        """Nothing is written yet."""
        self.path, self.rows, self.more = path, [], []                       # where; the table; the measures
        self._hidden = [(re.compile(r"S-1-5-21-[\d-]+"), "<account>"),       # an account's number; an address
                        (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<mail>")]
        for name, value in os.environ.items():                               # a failed check may show its environment
            if re.search("KEY|TOKEN|SECRET|PASS|AUTH|CREDENTIAL", name, re.I) and len(value) > 5:  # by its name
                self._hidden.append((re.compile(re.escape(value)), "<secret>"))  # never written
        temp = os.environ.get("TEMP", "")                                    # it may hold the person's name cut short
        for place, mark in ((str(ROOT.parent), "<here>"), (temp, "<temp>"), (str(Path.home()), "<home>")):  # in order
            for slash in ("\\", "/", "\\\\") if place else ():               # as it may be written
                self._hidden.append((re.compile(re.escape(place.replace("\\", slash)), re.I), mark))  # in any case
        for name, mark in (("USERNAME", "<name>"), ("COMPUTERNAME", "<pc>"), ("USERDOMAIN", "<pc>")):  # who this is
            if whole := os.environ.get(name):                                # as a word of its own
                self._hidden.append((re.compile(rf"(?<![^\W_]){re.escape(whole)}(?![^\W_])", re.I), mark))

    def clean(self, text: str) -> str:
        """`text` without the person."""
        for pattern, mark in self._hidden:                                   # each of them
            text = pattern.sub(lambda _: mark, text)                         # wherever it stands
        return text                                                          # to be written

    def add(self, what: str, how: str, good: "bool | None") -> None:
        """One row, shown and written at once: the window may be closed at any moment; `good` None: not run."""
        said = {True: "ok", False: "NOT OK", None: "not run"}[good]          # one of three
        self.rows.append(f"| {what} | {self.clean(how)} | {said} |".replace("\n", " "))  # one line
        print(f"  {said:8} {what}: {self.clean(how)}", flush=True)           # for whoever watches
        self.save()                                                          # nothing is lost

    def save(self) -> None:
        """Write what is known so far."""
        head = ["# The app's parts on a real PC", "", "| Check | Answer | |", "|---|---|---|"]  # a table
        self.path.write_text("\n".join([*head, *self.rows, "", *self.more, ""]), encoding="utf-8")  # one file


class Look:
    """One attach in the app's own terminal, its two questions answered as the app answers them."""

    def __init__(self):
        """Not open yet."""
        self.pty, self.begun, self.first, self.last = WinPty(), time.monotonic(), None, time.monotonic()  # its times
        self.output, self._rest, self.code = bytearray(), b"", None          # all of it; not yet looked at; its end
        self.pty.on_output(self._drawn), self.pty.on_exit(self._ended)       # set before it opens

    def _drawn(self, data: bytes) -> None:
        """One piece: kept, and its questions answered in the order they were asked."""
        self.last = time.monotonic()                                         # now
        self.first = self.first or (self.last if any(word.encode() in self.output + data for word in WORDS) else None)
        self.output += data                                                  # kept
        self._rest += data                                                   # a question may come in two pieces
        for asked in ASKED.finditer(self._rest):                             # each of them
            self.pty.feed_pty(IS if asked.group().endswith(b"[c") else STATES)  # at once
        ends = [asked.end() for asked in ASKED.finditer(self._rest)]         # where each one ended
        self._rest = self._rest[ends[-1] if ends else 0:][-16:]              # what may be the start of another

    def _ended(self, code: int) -> None:
        """Its end."""
        self.code = code                                                     # told once

    async def quiet(self, seconds: float = 1.5, most: float = 30.0) -> None:
        """Wait until nothing was drawn for `seconds`, from now on."""
        begun = time.monotonic()                                             # what was drawn before does not count
        while self.code is None and (now := time.monotonic()) - begun < most and now - max(begun, self.last) < seconds:
            await asyncio.sleep(0.05)                                        # it may still draw: the loop's turn

    def said(self) -> str:
        """What is known of its output, and nothing of its text."""
        words = [word for word in WORDS if word.encode() in self.output]     # its own sentences
        states = [one.decode() for one in re.findall(rb"\x1b\]7501;(state=[a-z]+)", self.output)]  # never what follows
        first = "no first text" if self.first is None else f"first text after {self.first - self.begun:.2f} s"
        return (f"{first}, quiet after {self.last - self.begun:.2f} s, {len(self.output)} bytes; "
                f"said {', '.join(words) or 'none of its known sentences'}; states {', '.join(states) or 'none'}")

    async def close(self) -> str:
        """Close it; how long that took, and its code."""
        begun = time.monotonic()                                             # asked
        code = await self.pty.close()                                        # the hangup
        return f"closed in {time.monotonic() - begun:.2f} s, code {code if code is None else hex(code)}"  # said


class Claude:
    """The Claude Code of this PC, run as the app runs it, and the one session of this check."""

    def __init__(self, folder: Path):
        """`folder`: where its session works."""
        self.folder, self.environ = str(folder), WinEnv().pty_environment()  # as every program of the app gets it
        self.program, self.name = run.program(EXECUTABLE, self.environ), ""  # found, or its error; no session yet

    async def ask(self, *words: str, seconds: float = 60.0) -> run.Ran:
        """One command, to its end."""
        return await run.run([EXECUTABLE, *words], self.folder, self.environ, seconds, 1 << 22)  # bounded

    async def rows(self) -> "list[dict]":
        """The list of all sessions."""
        return json.loads((await self.ask("agents", "--json", "--all")).stdout)  # as it is written

    async def row(self) -> dict:
        """This check's own session in it; empty when it is not there."""
        return next((row for row in await self.rows() if row.get("id") == self.name), {})  # by its id

    async def served(self) -> bool:
        """Whether its background service runs."""
        return b"not running" not in (await self.ask("daemon", "status")).stdout  # its own words

    async def look(self) -> Look:
        """The session attached in the app's own terminal, once it is drawn."""
        look = Look()                                                        # a fresh one
        await look.pty.open([EXECUTABLE, "attach", self.name], self.folder, self.environ, 120, 30)  # as the app does
        await look.quiet()                                                   # drawn
        return look                                                          # to be used


def parts(report: Report) -> None:
    """The first part: each file of checks in a process of its own."""
    print(FIRST, flush=True)                                                 # what happens now
    for path in sorted(HERE.glob("real_*.py")):                              # in a fixed order
        with tempfile.TemporaryDirectory(prefix="haides-", ignore_cleanup_errors=True) as own:  # goes with all it holds
            line = [sys.executable, *LINE, "--basetemp", os.path.join(own, "t"), str(path)]  # no other folder is made
            try:
                ran = subprocess.run(line, cwd=ROOT, timeout=FILE_S, capture_output=True, text=True, encoding="utf-8",
                                     errors="replace", env={**os.environ, "PYTHONUTF8": "1"})  # accents, as written
                text, good = ran.stdout + ran.stderr, ran.returncode == 0    # all of it
            except subprocess.TimeoutExpired:                                # it stood still
                text, good = f"no end within {FILE_S} s", False              # said
        ends = [line for line in text.splitlines() if re.search(r"\d (passed|failed|error)", line)]  # `5 passed in 2 s`
        last = (ends or text.strip().splitlines() or [""])[-1]               # its last word, or what stopped it
        report.add(path.stem.removeprefix("real_"), last, good)              # one row
        report.more += [f"## {path.stem}", "", "```", report.clean(text.strip()), "```", ""]  # what it measured
        report.save()                                                        # that too


async def session(report: Report, claude: Claude) -> None:
    """The second part, step by step; each step says what it saw."""
    said = await claude.ask("--version")                                     # which one it is
    report.add("Claude Code", said.stdout.decode("utf-8", "replace").strip(), said.code == 0)  # its version
    if not await started(report, claude):                                    # no session, no check
        return                                                               # said there
    try:
        for step in (listed, attached, pushed_out, woken):                   # one after the other
            try:
                await asyncio.wait_for(step(report, claude), STEP_S)         # never for ever: somebody waits here
            except TimeoutError as error:                                    # the ones after it would stand still too
                raise TimeoutError(f"the step «{step.__name__}» stood still for {STEP_S} s") from error  # which one
    finally:
        for how in ("stop", "rm"):                                           # its own session alone
            await claude.ask(how, claude.name)                               # by its exact id
        report.add("the check's own session removed", "", not await claude.row())  # not in the list any more


async def started(report: Report, claude: Claude) -> bool:
    """Start the one session; the trust question first, when Claude Code asks it."""
    for again in (False, True):                                              # once more after the person's yes
        begun = time.monotonic()                                             # asked
        ran = await claude.ask("--bg", PROMPT)                               # as the app starts one
        words = (ran.stdout + ran.stderr).decode("utf-8", "replace")         # both
        if ran.code == 0 or again or "not trusted" not in words:             # an answer, whichever
            break                                                            # said below
        print(TRUST, flush=True)                                             # what to do now
        subprocess.run([claude.program], cwd=claude.folder)                  # in this window
    found = re.search(r"\b[0-9a-f]{8}\b", ran.stdout.decode("utf-8", "replace"))  # its id
    claude.name = found.group() if found else ""                             # none: it did not start
    why = "" if ran.code == 0 else ": " + words.strip()                      # its own words, cleaned
    report.add("a session started", f"{time.monotonic() - begun:.2f} s, code {ran.code}{why}", bool(found))
    return bool(found)                                                       # whether there is one


async def listed(report: Report, claude: Claude) -> None:
    """The list read ten times, and the session's own answer waited for."""
    took = []                                                                # each reading
    for _ in range(10):                                                      # one after the other
        begun = time.monotonic()                                             # asked
        row = await claude.row()                                             # read
        took.append(time.monotonic() - begun)                                # so long
    report.add("the list read 10 times", f"{min(took):.2f} to {max(took):.2f} s; its fields {sorted(row)}", bool(row))
    until = time.monotonic() + 60                                            # it answers one word
    while (row := await claude.row()).get("state") != "done" and time.monotonic() < until:  # not yet
        await asyncio.sleep(1)                                               # as the app reads it
    report.add("it answered", f"state {row.get('state')}, status {row.get('status')}", row.get("state") == "done")


async def attached(report: Report, claude: Claude) -> None:
    """Attached in the app's own terminal: drawn, typed in, given another size, closed; the session goes on."""
    look = await claude.look()                                               # drawn
    report.add("attached in the app's own terminal", look.said(), look.code is None and b"hello" in look.output)
    before = len(look.output)                                                # from here
    look.pty.feed_pty("\u00e8 \u00fc \u20ac".encode()), await look.quiet(0.7)  # typed, never sent
    typed = look.output[before:].decode("utf-8", "replace")                  # what was drawn for it
    good = all(letter in typed for letter in "\u00e8\u00fc\u20ac")           # each letter
    look.pty.feed_pty(b"\x7f" * 5), await look.quiet(0.7)                    # taken back
    report.add("letters with accents typed", "drawn as they were typed" if good else "not drawn as typed", good)
    before = len(look.output)                                                # from here
    look.pty.resize(90, 25), await look.quiet(1.0)                           # a smaller window
    report.add("another size", f"{len(look.output) - before} bytes drawn anew", len(look.output) > before)
    ended = await look.close()                                               # the terminal goes
    await asyncio.sleep(2)                                                   # and the session?
    row = await claude.row()                                                 # as it is listed now
    report.add("its terminal closed", f"{ended}; the session: state {row.get('state')}, status {row.get('status')}, "
               f"{'runs' if row.get('pid') else 'does not run'}", bool(row.get("pid")))


async def pushed_out(report: Report, claude: Claude) -> None:
    """A second attach to the same session: what the first one says and how it ends."""
    first, second = await claude.look(), await claude.look()                 # one after the other
    await first.quiet(1.0, 5.0)                                              # its last words
    report.add("attached twice at once", f"the first: {first.said()}; code {first.code}; the second: {second.said()}",
               first.code == 0 and WORDS[-1].encode() in first.output and second.code is None)
    await first.close(), await second.close()                                # both


async def woken(report: Report, claude: Claude) -> None:
    """The background service gone, then started by an attach: does closing that attach's terminal leave it alive?"""
    what = "the service started by an attach outlives its terminal"          # the question
    await claude.ask("stop", claude.name)                                    # its own session alone
    until = time.monotonic() + 90                                            # it leaves when no session runs
    while (there := await claude.served()) and time.monotonic() < until:     # not yet
        await asyncio.sleep(2)                                               # a little later
    if there:                                                                # the person has another session
        return report.add(what, "the service did not leave: another session runs", None)  # nothing can be said
    before = programs_now()                                                  # who runs
    look = await claude.look()                                               # it starts the service
    said, new = look.said(), {pid: one for pid, one in programs_now().items() if pid not in before}  # what came
    new = {pid: one for pid, one in new.items() if "claude" in one[1].lower() and pid != look.pty.pid}  # not the attach
    names = [f"{name} started by {running_name(parent, before, new)}" for parent, name in new.values()]  # by whom
    ended = await look.close()                                               # its terminal goes
    await asyncio.sleep(3)                                                   # and the others?
    row, there, now = await claude.row(), await claude.served(), programs_now()  # as they are now
    stay = sum(pid in now for pid in new)                                    # of those that came
    again = await claude.look()                                              # once more
    good = there and bool(row.get("pid")) and again.code is None and WORDS[1].encode() not in again.output
    report.add(what, f"{said}; came with it: {', '.join(names) or 'no other claude.exe'}; {ended}; 3 s later: service "
               f"{'runs' if there else 'GONE'}, session {'runs' if row.get('pid') else 'DOES NOT RUN'}, {stay} of "
               f"{len(names)} still there; attached again: {again.said()}", good)
    await again.close()                                                      # done


def programs_now() -> "dict[int, tuple[int, str]]":
    """The processes of this PC now; none when it does not say: the question is answered without them too. Kept here,
    never written."""
    try:
        return running()                                                     # by number
    except OSError:                                                          # a PC that refuses its own list
        return {}                                                            # nothing is known of its processes


def running_name(pid: int, *lists: "dict[int, tuple[int, str]]") -> str:
    """The program's name of the process `pid` in one of `lists`."""
    return next((one[pid][1] for one in lists if pid in one), "a program that has gone")  # its name alone


def main(words: "list[str]") -> int:
    """Both parts, and the report."""
    report = Report(Path(words[0]).absolute())                               # one file
    system = sys.getwindowsversion()                                         # which one this is
    report.add("this PC", f"build {system.build}, Python {sys.version.split()[0]}", True)  # no more than that
    if "--session" not in words:                                             # the second part alone, when it is asked
        parts(report)                                                        # the first
    if "--yes" in words or input(SECOND).strip().lower() not in ("no", "n"):  # the person's own yes
        probe = Path.home() / "claude-probe"                                 # the folder of the first check, if there
        folder = (probe if probe.is_dir() else ROOT.parent) / "haides-check"  # its yes counts for what is in it
        folder.mkdir(exist_ok=True)                                          # empty
        try:
            asyncio.run(session(report, Claude(folder)))                     # step by step
        except Exception as error:                                           # noqa: BLE001 whatever it was, it is said
            report.add("the second part broke off", f"{type(error).__name__}: {error}", False)  # cleaned as the rest
        with contextlib.suppress(OSError):                                   # something is in it: not this check's
            folder.rmdir()                                                   # nothing of it is left
    else:                                                                    # the person said no
        report.add("Claude Code", "left out", None)                          # said
    report.save()                                                            # the end
    print(f"\nDone. The answers are in the file {report.path.name}, in the folder of this check.", flush=True)
    return 1 if any("NOT OK" in row for row in report.rows) else 0           # for whoever started it


if __name__ == "__main__":                                                   # `python -m tests.windows.pc`
    sys.exit(main(sys.argv[1:]))                                             # the report's place
