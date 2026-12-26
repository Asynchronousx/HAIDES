#!/usr/bin/env python3
"""A made-up coding CLI that keeps each session in a file of its own and goes on with one of another account, for the
tests of `usecases/carry`: `carries [--session ID | --fork FILE]`. Its folder is `CARRIES_HOME`; a session is
`sessions/<id>.txt`, a line for each thing said. It tells its terminal what it does and how to resume it. What is typed is
a prompt: it is answered at once, `work` goes on until Escape, `exit` ends it. With the file `refuses` in its folder it
goes on with nobody's session.
"""
import base64
import hashlib
import os
import secrets
import sys
import time
import tty
from pathlib import Path

HOME = Path(os.environ["CARRIES_HOME"])


def say(text: str) -> None:
    """Drawn, or told to the terminal."""
    os.write(1, text.encode())


def b64(text: str) -> str:
    """As the protocol carries a text."""
    return base64.b64encode(text.encode()).decode()


def resumes(id: str) -> str:
    """How this session is opened again, signed with the terminal's own token."""
    argv, token = ",".join(map(b64, (sys.argv[0], "--session", id))), os.environ.get("OSC7577_TOKEN", "")
    body = f"pid={os.getpid()}:time={int(time.time())}:argv={argv}:cwd={b64(os.getcwd())}"
    return f"\x1b]7577;{body}:mac={hashlib.sha256(f'{body}:{token}'.encode()).hexdigest()}\x07"


def main() -> int:
    """One session, until its terminal goes."""
    how, what = (sys.argv + ["", ""])[1:3]
    id = what if how == "--session" else secrets.token_hex(4)
    file = HOME / "sessions" / f"{id}.txt"
    file.parent.mkdir(parents=True, exist_ok=True)
    if how == "--fork" and (HOME / "refuses").exists():
        say("it cannot read that")
        return 3
    if how == "--fork":                                                      # a copy of its own, at once
        file.write_text(Path(what).read_text(encoding="utf-8"), encoding="utf-8")
    tty.setraw(0)
    said = file.read_text(encoding="utf-8") if file.exists() else ""
    say(f"\x1b[2J\x1b[H{said.replace(chr(10), chr(13) + chr(10))}\x1b]7501;state=idle\x07{resumes(id)}")
    line = b""
    while data := os.read(0, 1024):
        for key in data:
            if key == 0x1B:                                                  # a turn ends
                say("\x1b]7501;state=idle\x07")
            elif key != 0x0D:
                line += bytes([key])
            elif line == b"exit":
                return 0
            else:
                text, line = line.decode(), b""
                with file.open("a", encoding="utf-8") as kept:
                    kept.write(f"{text}\nyou said {text}\n")
                say(f"\x1b]7501;state=working\x07{text}\r\nyou said {text}\r\n")
                say("" if text == "work" else "\x1b]7501;state=done\x07")
    return 0


if __name__ == "__main__":
    sys.exit(main())
