"""The app started from a checkout that is full of programs with the names of those it runs, as a terminal that stands
there starts it: that system runs a bare name from the current folder before it looks in the PATH. On a machine that is
thrown away afterwards."""
import asyncio                                                               # the app
import subprocess                                                            # one of them, run on purpose

from tests.windows.lab_app import ROOT, session_used, shell_used, shown, world  # noqa: F401 the app; its folders
from tests.windows.programs import program                                   # a real one of each name

# Every program that a line of `ade/` starts by its name, on any host; the shells; what a terminal is made of.
NAMES = ("agy", "bash", "chromium", "claude", "cmd", "codex", "conhost", "dconf", "env", "fc-list", "flatpak", "gdbus",
         "git", "google-chrome", "node", "openconsole", "opencode", "pi", "powershell", "ps", "pwsh", "python", "sh",
         "systemd-run", "taskkill", "where", "xdg-open")
SAYS = "import sys\nwith open({ran!r}, 'a') as ran:\n    print({name!r}, sys.argv[1:], file=ran)\n"  # its name


def test_no_program_of_the_folder_it_is_started_from_is_run(world, tmp_path):  # noqa: F811 the app's own fixture
    # Catches: a checkout with a `git.exe` or a `dconf.exe` in it, which runs as soon as the app is started from a
    # terminal that stands there, before anybody has trusted anything.
    ran = tmp_path / "ran.txt"                                               # who ran, and with which words
    for name in NAMES:                                                       # each of them, in the checkout itself
        program(world["app"], name, SAYS.format(ran=str(ran), name=name))    # it only says that it ran
    subprocess.run([str(world["app"] / "dconf.exe"), "one"], check=True)     # on purpose
    assert ran.read_text("utf-8") == "dconf ['one']\n"                       # so it would be seen
    ran.unlink()                                                             # from here on

    async def used() -> None:
        """The app as a person uses it, from that folder and over it."""
        async with shown(world, world["app"]) as page:                       # its page
            await session_used(page, world)                                  # a session, git's answers, a file
            await shell_used(page)                                           # the person's shell
    world["env"]["PYTHONPATH"] = str(ROOT)                                   # the app is there, and is not installed
    try:
        asyncio.run(used())                                                  # to its end
    finally:                                                                 # one that ran may have stopped it
        who = ran.read_text("utf-8") if ran.exists() else ""                 # each that ran
        print("ran from that folder:", who or "none")                        # part of the answer
    assert who == ""                                                         # none of them
