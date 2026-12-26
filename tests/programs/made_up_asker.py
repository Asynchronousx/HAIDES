#!/usr/bin/env python3
"""A made-up coding CLI that asks before it begins, as Antigravity 1.6.2, Codex 0.179.0 and Pi 1.11.0 do in a folder that
is new to them: until it has a yes it has no session, tells no id and sends nothing. It runs on every host: for
`tests/e2e/test_not_begun.py`, and for `tests/native/begins.py` on a real machine.

It fills its whole screen, and begins as `starts_deaf.py` does: it reads its size, hears of no other one for a moment, and
draws at the size that it read. Its last row says which that was.

    asker [-- PROMPT] | --session ID | list

`ASKER_HOME` (`~/.asker`) holds `trusted`, a folder a line; `sessions`, `<id>  <title>` a line, which `list` prints; and
`happened`, a JSON line for each start, each question, each key and each prompt that it was sent.
"""
import base64                                                                # a title, as a terminal is told it
import json                                                                  # what happened
import os                                                                    # its terminal, its folder
import sys                                                                   # its words
import threading                                                             # its size is looked at beside the keys
import time                                                                  # a turn takes a moment

HOME = os.environ.get("ASKER_HOME") or os.path.expanduser("~/.asker")        # an account's
LOADS_S, DEAF_S = 0.6, 0.25                                                  # the two parts of its start
DRAWS = threading.Lock()                                                     # one drawing at a time
SHOWN = {"words": "", "size": (0, 0)}                                        # what its screen has, and for which size


def raw() -> None:
    """Every key as it is typed, nothing drawn by the terminal."""
    if os.name != "nt":                                                      # the other two
        import tty                                                           # there alone
        return tty.setraw(0)
    import ctypes                                                            # that system's calls
    calls = ctypes.windll.kernel32
    calls.SetConsoleMode(calls.GetStdHandle(-10), 0x0200)                    # `ENABLE_VIRTUAL_TERMINAL_INPUT` alone


def keys() -> bytes:
    """What is typed next; empty when the terminal is gone."""
    return sys.stdin.buffer.raw.read(1000) or b""


def draw() -> None:
    """The whole screen, wiped first: its words, a text in every row, its size in the last."""
    cols, rows = SHOWN["size"]
    lines = [SHOWN["words"], *["a row"] * (rows - 2), f"drawn at {cols}x{rows}"]
    os.write(1, ("\x1b[2J" + "".join(f"\x1b[{row};1H{line}" for row, line in enumerate(lines, 1))).encode())


def begins() -> None:
    """Its start: it loads, reads its size and wipes, loads on, and only from then on hears of another size."""
    time.sleep(LOADS_S)
    SHOWN["size"] = tuple(os.get_terminal_size(1))
    os.write(1, b"\x1b[?1049h\x1b[H\x1b[J")
    time.sleep(DEAF_S)
    threading.Thread(target=follows, args=(tuple(os.get_terminal_size(1)),), daemon=True).start()


def follows(last: "tuple[int, int]") -> None:
    """Drawn anew at each size that comes after `last`: one that came before is missed, as by the real ones."""
    while True:
        time.sleep(0.02)
        if (now := tuple(os.get_terminal_size(1))) != last:
            with DRAWS:
                last = SHOWN["size"] = now
                draw()


def lines(name: str) -> "list[str]":
    """One of its files; none yet."""
    path = os.path.join(HOME, name)
    return open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else []


def add(name: str, text: str) -> None:
    """One more line there."""
    with open(os.path.join(HOME, name), "a", encoding="utf-8") as file:
        file.write(text + "\n")


def tell(state: str, words: str, title: str = "") -> None:
    """Its terminal hears what it does, with its session's title, and shows it; again at each new size."""
    named = f":title={base64.b64encode(title.encode()).decode()}" if title else ""
    with DRAWS:
        os.write(1, f"\x1b]7501;state={state}{named}\x07".encode())
        SHOWN["words"] = words
        draw()                                                               # and at each size that comes later


def trusted() -> None:
    """The question about this folder: only Enter is a yes, and a key it does not know changes nothing."""
    folder = os.getcwd()
    if folder in lines("trusted"):
        return
    add("happened", json.dumps({"asks": folder}))
    tell("blocked:kind=permission", "Do you trust the contents of this project?")
    while True:
        key = keys()
        add("happened", json.dumps({"key": key.decode("latin-1")}))
        if b"\x03" in key or not key:                                        # it ends, and has kept nothing
            sys.exit(130)
        if b"\r" in key:
            return add("trusted", folder)


def turn(id: "str | None", prompt: str) -> str:
    """One prompt, answered; the first makes the session."""
    add("happened", json.dumps({"sent": prompt}))
    if id is None:
        id = os.urandom(4).hex()
        add("sessions", f"{id}  {prompt}")
    tell("working", "Working", prompt)
    time.sleep(0.3)
    tell("done", f"You said {prompt}", prompt)
    return id


def main() -> None:
    """Asked for its list, or a session in a terminal."""
    os.makedirs(HOME, exist_ok=True)
    if sys.argv[1:] == ["list"]:
        return print("\n".join(lines("sessions")))
    add("happened", json.dumps({"start": sys.argv[1:]}))
    raw(), begins()
    id = sys.argv[2] if sys.argv[1:2] == ["--session"] else None
    trusted()
    title = next((line.split("  ", 1)[1] for line in lines("sessions") if id and line.startswith(id)), "")
    tell("idle", "Ready", title)
    if sys.argv[1:2] == ["--"]:
        id = turn(id, sys.argv[2])
    typed = b""
    while key := keys():                                           # until its window is closed
        typed += key
        if b"\r" in typed:
            id, typed = turn(id, typed.split(b"\r")[0].decode("utf-8", "replace")), b""


if __name__ == "__main__":
    main()
