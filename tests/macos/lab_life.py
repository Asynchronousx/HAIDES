"""The backend's own life on the second host, from source, over a made-up Claude Code: started with no window, a session
begun in it, its page opened in a window of Chrome's (twice: Chrome starts, then Chrome runs), ended by `haides --stop` while
the session goes on; then started by the system itself from the agent that `haides --autostart on` writes, as at a login,
ended again, switched off and on in the system's own list, the agent taken away.

    python -m tests.macos.lab_life

It writes in the account's own home and asks the system's own service manager: on a machine of the lab alone, which is
thrown away afterwards. What it says is in `out/`. Exit code 0 when every step went."""
from __future__ import annotations

import json                                                                  # what the client answers
import os                                                                    # whether this is such a machine; a process
import re                                                                    # one line of the system's list
import subprocess                                                            # the command line, as a person types it
import sys                                                                   # this interpreter
import time                                                                  # the bounds
from pathlib import Path                                                     # files

from ade.adapters import hosted                                              # the folders of the app there
from ade.adapters.control_file import ControlFile                            # which backend runs
from ade.cli import ade as client                                            # how the command line finds it
from tests.macos import on_screen                                            # the windows, by the window server
from tests.native import facts_macos, world                                  # a manual; the person's things
from tests.native.desk_macos import Desk, told                               # one of the system's programs
from tests.native.said import NotSo, Story                                   # what a run says

ROOT, OUT = Path(__file__).resolve().parents[2], Path("out").resolve()       # the repository; what is brought back
AGENT = Path.home() / "Library" / "LaunchAgents" / "haides.backend.plist"    # what `--autostart on` writes
DOMAIN = f"gui/{os.getuid()}"                                                # this account's session, for the manager
SERVICE = f"{DOMAIN}/haides.backend"                                         # the agent in it
TOLD = re.compile(r"^\s*(state|path|program|pid|spawn type|last exit code|working directory|stdout path|properties) = .*", re.M)
UP_S, GONE_S = 30.0, 10.0                                                    # until a backend answers; until it is gone
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"      # its program, where its installer puts it
WELCOMED = Path.home() / "Library/Application Support/Google/Chrome/First Run"  # its mark that its welcome was answered
DRAWN_S = 75.0                                                               # a first start: the system reads the whole program


class Life:
    """The command line of the app from source, and the backend it is about."""

    def __init__(self, story: Story, made: world.World):
        """`made`: the made-up Claude Code, on the PATH as its installer leaves it, and the person's checkout."""
        self.story, self.made = story, made                                  # what it works with
        self.env = {**os.environ, "PATH": f"{made.claude.parent}{os.pathsep}{os.environ['PATH']}"}  # a person's shell

    def haides(self, *words: str) -> "tuple[int, str]":
        """`haides <words>` in the person's checkout: its code and all that it says; both kept."""
        begun = time.monotonic()                                             # from here
        ran = subprocess.run([sys.executable, "-m", "ade", *words], cwd=ROOT, env=self.env, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=120)          # bounded
        said = " / ".join(part.strip() for part in (ran.stdout, ran.stderr) if part.strip())  # both ways
        self.story.fact(f"haides {' '.join(words)[:60]}", f"[{ran.returncode}, {time.monotonic() - begun:.2f} s] {said[:600]}")
        return ran.returncode, ran.stdout.strip() or ran.stderr.strip()      # its answer

    def backend(self, bound_s: float = 0.0) -> "int | None":
        """The number of the backend that runs and answers, waited for at most `bound_s`; None: none."""
        end = time.monotonic() + bound_s                                     # bounded
        while True:                                                          # until then
            try:
                return client.find_backend(ControlFile(hosted.env())).pid    # its file, its process, its port
            except (client.NoBackend, client.StaleBackend):                  # none
                if time.monotonic() >= end:                                  # nor will it be
                    return None                                              # said
                time.sleep(0.2)                                              # a pause

    def ended(self, pid: int) -> None:
        """`haides --stop`: 0, its process and its file gone, and no other in its place some seconds later."""
        code, said = self.haides("--stop")                                   # as a person ends it
        if code != 0 or "has ended" not in said:                             # refused, or still ending
            raise NotSo(f"--stop: {code}: {said}")                           # its words
        if there(pid) or ControlFile(hosted.env()).read() is not None:       # still there
            raise NotSo(f"process {pid} there: {there(pid)}; its file is still there")  # said
        time.sleep(4.0)                                                      # a service manager's own pace
        if (other := self.backend()) is not None:                            # started again behind the person's back
            raise NotSo(f"another backend runs: {other}")                    # said


def there(pid: int) -> bool:
    """Whether the process `pid` runs, as the system lists it."""
    return bool(re.fullmatch(r"\d+", told("ps", "-o", "pid=", "-p", str(pid)).strip()))  # its number, or nothing


def process(pid: int) -> "dict[str, object]":
    """The process as the system tells it: who started it, its group, its session, its line, the folder it stands in."""
    return {"ps": " ".join(told("ps", "-ww", "-o", "pid=,ppid=,pgid=,pri=,nice=,command=", "-p", str(pid)).split()),
            "leads its session": os.getsid(pid) == pid, "folder": Desk("ps").folder_of(pid)}  # who has it, where it is


# ---- the steps --------------------------------------------------------------------------------------------------------
def by_hand(story: Story, life: Life) -> None:
    """Started, asked, ended, asked again."""
    with story.step("a backend with no window is started, a session begun in it"):  # as a person types it
        code, said = life.haides("--no-window")                              # one line, and back
        if code != 0 or (pid := life.backend()) is None:                     # it did not start
            raise NotSo(f"--no-window: {code}: {said}")                      # its words
        story.fact("the backend", process(pid))                              # what it is
        code, said = life.haides("start", str(life.made.folder), "how are you")  # a session
        if code != 0 or json.loads(said).get("ok") is not True:              # refused
            raise NotSo(f"start: {said[:400]}")                              # its words
    a_window(story, life)                                                    # its page, while the backend runs
    with story.step("haides --stop ends it, and the session goes on"):       # the kernel's watch, its arguments
        service = json.loads((life.made.claude.parent / "sessions.json").read_text("utf-8"))["service"]  # the made-up one's
        life.ended(life.backend())                                           # its process, its file, no other
        story.fact("the session's own process", {"pid": service, "there": there(service)})  # apart from the backend
        if not there(service):                                               # it was ended with it
            raise NotSo("the session's process has gone with the backend")   # said
    with story.step("haides --stop with none running says so"):              # another code
        if life.haides("--stop")[0] != client.EXIT_NO_BACKEND:               # 2
            raise NotSo("not said by its code")                              # said


def a_window(story: Story, life: Life) -> None:
    """`haides`, twice: a window of Chrome's with the page in it, beside whatever that program has open."""
    if not Path(CHROME).is_file():                                           # not on this machine
        return story.fact("Chrome", "is not on this machine")                # said, not tried
    app = str(Path(CHROME).parents[2])                                       # as a person has it, who has opened it before:
    WELCOMED.parent.mkdir(parents=True, exist_ok=True), WELCOMED.touch()     # its own welcome was answered,
    told("sudo", "-n", "xattr", "-dr", "com.apple.quarantine", app)          # and the system's question about a download
    story.fact("Chrome's marks", told("xattr", "-l", app)[:300] or "none")   # none left that asks
    desk, before = Desk("Google Chrome"), 0                                  # its windows; none yet
    for turn in ("Chrome starts", "Chrome runs"):                            # both ways
        with story.step(f"haides opens its page in a window of its own: {turn}"):  # as a person types it
            code, said = life.haides()                                       # the running backend is asked
            begun, drawn = time.monotonic(), []                              # from here
            while len(drawn) <= before and time.monotonic() - begun < DRAWN_S:  # until there is one more
                time.sleep(0.5)                                              # a pause
                drawn = [window for one in desk.processes() if one.line.startswith(CHROME)  # of its first process
                         for window in on_screen.windows(one.pid) if window[3] > 300]  # as large as a page
            took = time.monotonic() - begun                                  # how long a person waits
            time.sleep(4.0), desk.picture(OUT / "pictures" / f"life-{turn}.png")  # the page has loaded
            story.fact(turn, {"after s": round(took, 1), "layer and place": drawn, "its windows": desk.windows()})  # by name
            if code != 0 or len(drawn) <= before:                            # refused, or nothing opened
                raise NotSo(f"no window more: {code}: {said}")               # its words
            before = len(drawn)                                              # so many now


def by_the_system(story: Story, life: Life) -> None:
    """The agent written, started by the service manager as it does at a login, ended."""
    with story.step("haides --autostart on writes an agent that the system takes"):  # its own check of it
        code, said = life.haides("--autostart", "on")                        # as a person types it
        story.fact("the agent", {"plutil": told("plutil", "-lint", str(AGENT)), "text": AGENT.read_text("utf-8")[-900:]})  # it
        if code != 0 or life.haides("--autostart", "status")[1][:3] != "on:":  # refused, or not on
            raise NotSo(f"on: {code}: {said}")                               # its words
    with story.step("the system starts the backend from it, and the backend finds the CLI"):  # what a login does
        story.fact("bootstrap", told("launchctl", "bootstrap", DOMAIN, str(AGENT)) or "taken")  # its words, or none
        pid = life.backend(UP_S)                                             # it answers
        said = told("launchctl", "print", SERVICE)                           # all that the manager knows of it
        story.fact("the service", [line.group(0).strip() for line in TOLD.finditer(said)] or said[:400])  # the lines that count
        if pid is None:                                                      # it never came
            raise NotSo("no backend answers")                                # said
        story.fact("the backend of a login", process(pid))                   # what it is
        time.sleep(2.0), Desk("ps").picture(OUT / "pictures" / "life-login.png")  # what the system says of a new item
        rows = told("sh", "-c", "sudo -n sfltool dumpbtm 2>&1 | grep -i -B4 -A14 'haides.backend' | head -40")  # its list
        story.fact("as Login Items names it", rows)                          # its name there
        if str(life.made.folder) not in life.haides("state")[1]:             # the session begun before
            raise NotSo("the session is not in its list")                    # the CLI was not found
    with story.step("haides --stop ends it too, and the system starts no other"):  # it is not kept alive
        life.ended(life.backend())                                           # as above


def switched(story: Story, life: Life) -> None:
    """Switched off and on in the system's own list, then the agent taken away."""
    with story.step("an agent switched off in the system's list is said, and never switched on"):  # a person did it
        told("launchctl", "disable", SERVICE)                                # as its settings do
        story.fact("the list", [line.strip() for line in told("launchctl", "print-disabled", DOMAIN).splitlines() if "haides" in line])
        said = life.haides("--autostart", "status")[1], life.haides("--autostart", "on")[1]  # both say it
        still = life.haides("--autostart", "status")[1]                      # after `on`
        told("launchctl", "enable", SERVICE)                                 # by the person again
        if not all("switched off" in one for one in (*said, still)):         # not said, or switched on
            raise NotSo("not said")                                          # in one of them
        if life.haides("--autostart", "status")[1][:3] != "on:":             # and on again
            raise NotSo("still said to be switched off")                     # said
    with story.step("haides --autostart off takes the agent away"):          # its own
        code, said = life.haides("--autostart", "off")                       # as a person types it
        told("launchctl", "bootout", SERVICE)                                # the run's own service
        if code != 0 or AGENT.exists() or life.haides("--autostart", "status")[1][:4] != "off:":  # still there
            raise NotSo(f"off: {code}: {said}")                              # its words


def main() -> int:
    """Every step, one after the other."""
    if os.environ.get("GITHUB_ACTIONS") != "true":                           # somebody's own machine
        print("lab_life: only on a machine of the lab: it writes in the account's own home", file=sys.stderr)  # said
        return 2                                                             # nothing was done
    story = Story(OUT)                                                       # nothing said yet
    life = Life(story, world.prepared(Path.home(), hosted.env().app_dirs().config, None))  # the person's things
    by_hand(story, life), by_the_system(story, life), switched(story, life)  # in this order
    page = facts_macos.manual("launchd.plist")                               # the system's own words on two keys
    for key in ("ProcessType", "AbandonProcessGroup"):                       # how it treats what the backend runs
        found = re.search(rf"^\s*{key} <.*?(?=^\s{{5}}\w+ <)", page, re.M | re.S)  # one entry
        story.fact(key, " ".join(found.group(0).split()) if found else "not found")  # whole
    print((OUT / "SUMMARY.txt").read_text(encoding="utf-8"), flush=True)     # all of it once more
    return 0 if story.whole else 1                                           # every step went


if __name__ == "__main__":                                                   # run by its name
    sys.exit(main())                                                         # its code
