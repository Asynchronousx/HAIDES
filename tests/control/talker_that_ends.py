#!/usr/bin/env python3
"""A made-up coding CLI that keeps a record of what was asked and answered, and can lead others: for
`tests/contract/test_lead_whole.py`. There is no model behind it: a prompt that begins with «HAIDES:» or «Run» and names
a command is done as a lead does it, by its own shell; «ask» waits for a key; any other is answered with a few words.

    talker --session ID [--prompt=TEXT]

It runs on every host. Its commands go through each of the shells that a session's own may be there, in turn (`shells`);
`<id>.ran` says of each which shell it was, its line, its code and what it printed first.

`TALKER_HOME` (`~/.talker`) holds `<id>.jsonl`: `{"type": "asked" | "said" | "over", "text": …}`. A command that it runs has its id in
`TALKER_SESSION`.
"""
import json                                                                  # the record
import os                                                                    # its terminal, its folder
import re                                                                    # the pasted text, a command in a line
import subprocess                                                            # what it runs
import sys                                                                   # its words

HOME, ID = os.environ.get("TALKER_HOME") or os.path.expanduser("~/.talker"), sys.argv[sys.argv.index("--session") + 1]
PASTED = re.compile(rb"\x1b\[200~(.*?)\x1b\[201~\r", re.S)                   # a line of ours; keys alone end in Enter
KEYS = re.compile(rb"([^\x1b\r]+)\r")
RAN = os.path.join(HOME, f"{ID}.ran")                                        # one JSON object a command
ENDS = open(os.path.join(HOME, "ends")).read().strip() if os.path.exists(os.path.join(HOME, "ends")) else "done"
ORDER = "order.txt"                                                          # where the page has an order go on the third host


def raw() -> None:
    """Every key as it is typed, nothing drawn by the terminal."""
    if os.name != "nt":                                                      # the other two
        import tty                                                           # there alone
        return tty.setraw(0)                                                 # all of it
    import ctypes                                                            # that system's calls
    calls = ctypes.windll.kernel32                                           # its console
    calls.SetConsoleMode(calls.GetStdHandle(-10), 0x0200)                    # `ENABLE_VIRTUAL_TERMINAL_INPUT` alone


def keys() -> bytes:
    """What is typed next; empty when the terminal is gone."""
    return sys.stdin.buffer.raw.read(65536)                                  # letters as they are, on the third host too


def shells() -> "list[list[str]]":
    """What a coding CLI runs a command by on this host, one after the other; the first words of each."""
    if os.name == "nt":                                                      # three that quote and find programs in three ways
        bash = os.path.join(os.environ.get("ProgramFiles", ""), "Git", "bin", "bash.exe")  # of Git, never of WSL
        return [["powershell", "-NoProfile", "-Command"], ["cmd", "/c"], *([[bash, "-c"]] if os.path.isfile(bash) else [])]
    return [["zsh", "-c"], ["bash", "-c"]] if sys.platform == "darwin" else [["bash", "-c"]]  # as they come with it


def tell(state: str) -> None:
    """The terminal hears what it does."""
    os.write(1, f"\x1b]7501;state={state}\x07{state}\r\n".encode())


def note(kind: str, text: str = "") -> None:
    """One more entry of the record."""
    with open(os.path.join(HOME, f"{ID}.jsonl"), "a", encoding="utf-8") as file:
        file.write(json.dumps({"type": kind, "text": text}) + "\n")


def runs(command: str) -> str:
    """What a command of its own prints."""
    ran = len(open(RAN, encoding="utf-8").readlines()) if os.path.exists(RAN) else 0  # so many before it
    shell = shells()[ran % len(shells())]                                    # the next one's turn
    done = subprocess.run([*shell, command], env={**os.environ, "TALKER_SESSION": ID}, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=30)  # both, as a model reads them
    said = done.stdout.decode("utf-8", "replace")                            # one of the shells writes in the console's old letters
    with open(RAN, "a", encoding="utf-8") as file:                           # kept for whoever looks
        first = " ".join(said.split())[:200]                                 # enough to tell a page from a refusal
        file.write(json.dumps({"shell": os.path.basename(shell[0]), "line": command.partition("\n")[0], "code": done.returncode,
                               "says": first}) + "\n")                       # one line
    return said                                                              # whole


def order(program: str, page: str, text: str) -> str:
    """Give the first session of the page that is one of this CLI a task; the page itself when it names none."""
    if (found := re.search(r"^  (\S+) .*Talker\s*$", page, re.M)) is None:   # it was refused
        return page.strip()                                                  # as it was told
    if os.name != "nt":                                                      # on its standard input
        return runs(f"{program} tell {found[1]} <<'EOF'\n{text}\nEOF")
    with open(ORDER, "w", encoding="utf-8") as file:                         # no shell there reads that alike
        file.write(text)                                                     # in the session's folder
    return runs(f"{program} tell {found[1]} --file {ORDER}")


def answer(prompt: str) -> str:
    """What it says in the end."""
    if (slow := re.search(r"slow (\d+)", prompt)):                          # review 25s: a turn of so many seconds
        import time; time.sleep(int(slow[1]))
    if (left := re.search(r"leave (\d+)", prompt)):                          # review 25s: it ends by itself in its turn
        import time; time.sleep(2); os._exit(int(left[1]))
    command = re.search(r"`([^`]+)`", prompt) if prompt.startswith(("HAIDES:", "Run ")) else None
    if command is None:                                                      # an order, or a person's words
        return "a better answer" if "send back" in prompt else "a first answer"
    printed, program = runs(command[1]), re.split(r" (?:lead|read)\b", command[1])[0]
    if prompt.startswith("Run "):                                            # what a person said to it
        return order(program, printed, "write it")
    if "a better answer" in printed:                                         # it holds
        return "all is well"
    return order(program, runs(f"{program} lead"), "send back: not good enough")


def turn(prompt: str) -> None:
    """One turn, told and recorded."""
    tell("working")
    note("asked", prompt)
    if prompt.endswith("ask"):                                               # a question of its own: one key answers it
        tell("blocked:kind=permission")
        note("key", keys().decode("utf-8", "replace"))                       # review 25s: what answered it
        tell("working")
    if prompt.endswith("breaks"):                                            # review 25s: the turn fails, as OpenCode tells it
        note("cut")
        return tell("idle")
    note("said", answer(prompt))
    note("over")
    tell(os.environ.get("TALKER_ENDS") or ENDS)


def main() -> None:
    """Its view, until the terminal goes."""
    raw()
    os.write(1, b"\x1b[?2004h")
    tell("idle")
    first = next((one.partition("=")[2] for one in sys.argv if one.startswith("--prompt=")), None)
    if first is not None:
        turn(first)
    waits = b""
    while data := keys():
        waits += data
        while found := PASTED.search(waits) or KEYS.search(waits):
            if found.re is PASTED and waits[:found.start()].strip():         # review 25s: words stood there already
                note("glued", waits[:found.end()].decode("utf-8", "replace"))
            waits = waits[found.end():]
            turn(found[1].decode().rstrip(" "))


if __name__ == "__main__":                                                   # as a program
    main()
