"""A made-up coding CLI for a real machine of the third host, run there as `madeup.exe` (`programs.program`): the lines
and the words of `tests/programs/made_up_cli.py`, which needs a Unix, as far as one process without a server does them.
A session lives in the terminal it was opened in and ends with it; what was said in it stays in a file of its own and is
there when it is opened again. Its description for the app is `THIRD` in `tests/native/other_cli.py`.

    madeup [--tells] [--model ID] [--session ID] [--prompt=TEXT]
    madeup models | login [status]

It says what it is doing (OSC 7501), when its terminal answered that it hears that before it answered what it is, and
with `--tells` how its session is opened again (OSC 7577). A line typed in it: `work [seconds]`, `permission [seconds]`
(after so long at work it waits, until `y` lets it go on), `exit`; any other text is answered at once. `MADEUP_HOME` is
its folder (`~/.madeup`).
"""
import base64                                                                # the free texts of the protocols
import hashlib                                                               # the checksum of a way back
import json                                                                  # what was said, kept
import os                                                                    # its folder, its terminal
import re                                                                    # keys that are no text
import sys                                                                   # its words
import threading                                                             # keys are read beside the drawing
import time                                                                  # work that takes a while
from pathlib import Path                                                     # files

from fake_claude import raw, reads, say                                      # the console of every system: the file beside this one

HOME = Path(os.environ.get("MADEUP_HOME") or Path.home() / ".madeup")        # an account's
WAIT_S = 5.0                                                                 # for the terminal's two answers
MODES = "\x1b[?1049h\x1b[?2004h"                                             # its own screen, a paste as one text
KEYS = re.compile(r"\x1b\[20[01]~|\x1b\[[0-9;<?]*[A-Za-z]")                  # the edges of a paste, a key that types nothing


def b64(text: str) -> str:
    """A free text as the protocols carry it."""
    return base64.b64encode(text.encode()).decode()                          # one line


class Session:
    """One session in this terminal: what it does, what was said."""

    def __init__(self, id: str, tells: bool, model: str):
        """As its file has it, or new; at rest."""
        self.id, self.tells, self.model = id or os.urandom(4).hex(), tells, model  # its own name, when none is given
        self.file = HOME / "sessions" / f"{self.id}.json"                    # one per session
        kept = json.loads(self.file.read_text("utf-8")) if self.file.exists() else {"title": "", "said": []}  # so far
        self.title, self.said = kept["title"], kept["said"]                  # its first words; what was said
        self.state, self.kind, self.next, self.line = "idle", "", None, ""   # at rest; nothing to come; nothing typed
        self.heard, self.token, self.told = False, os.environ.pop("OSC7577_TOKEN", ""), False  # its terminal's side

    def put(self, state: str, kind: str = "") -> None:
        """Another state, told to a terminal that hears it; the way back once there is something to come back to."""
        self.state, self.kind = state, kind                                  # as it is now
        if self.heard:                                                       # it asked for it
            more = (f":kind={kind}" if kind else "") + (f":title={b64(self.title)}" if self.title else "")  # what for
            say(f"\x1b]7501;state={state}{more}:app=madeup\x1b\\")           # one report
        if self.tells and self.token and self.title and not self.told:       # from its first message on
            argv = ",".join(b64(word) for word in ("madeup", "--tells", "--session", self.id))  # its file's line
            body = f"pid={os.getpid()}:time={int(time.time())}:argv={argv}:cwd={b64(os.getcwd())}"  # signed whole
            say(f"\x1b]7577;{body}:mac={hashlib.sha256(f'{body}:{self.token}'.encode()).hexdigest()}\x1b\\")  # once
            self.told = True                                                 # it does not change
        self.draw()                                                          # as a person sees it

    def sent(self, text: str) -> None:
        """A line: what it says is what happens."""
        self.title = self.title or text                                      # as the real ones name a session
        self.kept()                                                          # from its first message on
        verb, _, rest = text.partition(" ")                                  # what to do, for how long
        self.put("working")                                                  # from here on
        waits = verb in ("permission", "work")                               # one of the two that take a while
        self.next = (time.monotonic() + float(rest or 0.2) if waits else 0.0, verb, text)  # its end, at its time

    def goes_on(self) -> None:
        """The end of what is under way, once its time has come."""
        if self.next is None or time.monotonic() < self.next[0]:             # nothing, or not yet
            return
        (_when, verb, text), self.next = self.next, None                     # once
        if verb == "permission":                                             # it needs the person
            return self.put("blocked", "permission")                         # until a key
        self.answer("worked" if verb == "work" else f"you said {text}")      # over

    def answer(self, words: str) -> None:
        """The turn is over, with these words; they are kept."""
        self.said.append(words)                                              # after the others
        self.kept(), self.put("done")                                        # there is something to look at

    def kept(self) -> None:
        """What is there when it is opened again."""
        self.file.parent.mkdir(parents=True, exist_ok=True)                  # an account's first session
        self.file.write_text(json.dumps({"title": self.title, "said": self.said}), "utf-8")  # whole

    def typed(self, piece: str) -> None:
        """Keys: text, a line's end, or the answer to its question."""
        text = KEYS.sub("", piece)                                           # no arrow, no edge of a paste
        if self.state == "blocked" and text:                                 # an answer
            self.put("working"), self.answer("allowed" if text[0] == "y" else "refused")  # one key is enough
            return
        while text:                                                          # a piece may hold several lines
            line, end, text = text.partition("\r")                           # up to an Enter
            self.line += line                                                # typed so far
            if end and self.line.strip() == "exit":                          # it ends by itself
                sys.stdout.flush(), os._exit(0)                              # at once, whatever the reader waits for
            if end and self.line.strip():                                    # sent
                whole, self.line = self.line.strip(), ""                     # the next one
                self.sent(whole)                                             # it begins
        self.draw()                                                          # what was typed

    def draw(self) -> None:
        """Its whole screen."""
        size = os.get_terminal_size()                                        # as it is now
        lines = (f"madeup {size.columns}x{size.lines} {self.model}", f"state {self.state}", f"> {self.line}",
                 f"# {self.title}", *self.said[-5:])                         # as the other made-up one draws it
        say("\x1b[2J" + "".join(f"\x1b[{row};1H\x1b[K{line}" for row, line in enumerate(lines, 1)))  # whole


def heard(keys: "list[bytes]") -> "tuple[bool, int]":
    """Both questions asked: whether its terminal hears reports, by which answer came first; how much of `keys` was read.
    The second question every terminal answers."""
    say("\x1b]7501;?\x07\x1b[c")                                             # its own, then what the terminal is
    end = time.monotonic() + WAIT_S                                          # bounded
    while time.monotonic() < end:                                            # until then
        got = b"".join(keys)                                                 # so far
        if whole := re.search(rb"\x1b\[\?[0-9;]*c", got):                    # the terminal said what it is
            return b"\x1b]7501;?:" in got[:whole.start()], len(keys)         # and the app had spoken before, or not
        time.sleep(0.01)                                                     # a little later
    return False, len(keys)                                                  # nobody answers


def main(words: "list[str]") -> int:
    """What it was started as."""
    if words[:1] == ["models"]:                                              # one a line, its name after it
        print("small  Small, and quick\nlarge  Large")                       # as the other made-up one
        return 0                                                             # both
    signed = HOME / "signed-in"                                              # there: somebody is
    if words[:1] == ["login"]:                                               # its own sign-in, or whether somebody is
        if words[1:] != ["status"]:                                          # to be signed in
            HOME.mkdir(parents=True, exist_ok=True), signed.touch()          # nothing but a mark
        print("signed in" if signed.exists() else "nobody is signed in")     # said
        return 0 if signed.exists() else 1                                   # what a status line answers with
    given = dict(zip(words, words[1:]))                                      # each word and what follows it
    prompt = next((word.partition("=")[2] for word in words if word.startswith("--prompt=")), "")  # a first line
    session = Session(given.get("--session", ""), "--tells" in words, given.get("--model", ""))  # that one, or a new one
    keys: "list[bytes]" = []                                                 # as they come
    raw(), threading.Thread(target=reads, args=(keys,), daemon=True).start()  # a key is read when it is typed
    session.heard, read = heard(keys)                                        # what its terminal is
    say(MODES), session.put("idle")                                          # its own screen, at rest
    size = os.get_terminal_size()                                            # what it drew for
    if prompt:                                                               # its first line
        session.sent(prompt)                                                 # begun
    while True:                                                              # until its window is closed, or `exit`
        time.sleep(0.02)                                                     # its turn
        session.goes_on()                                                    # what is under way
        if (now := os.get_terminal_size()) != size:                          # larger or smaller
            size = now                                                       # known
            session.draw()                                                   # as every program that fills a window does
        for piece in keys[read:]:                                            # typed since
            read += 1                                                        # once
            session.typed(piece.decode("utf-8", "replace"))                  # text, Enter, an answer


if __name__ == "__main__":                                                   # run as `madeup.exe`
    sys.exit(main(sys.argv[1:]))                                             # its words
