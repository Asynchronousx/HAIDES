"""`windows.desktop` on the real system, with no window on the screen: the fonts it lists, what it refuses to open."""
import asyncio                                                               # the fonts are asked for on a loop

from ade.adapters.default_app import PROGRAM                                 # the refusal's words
from ade.adapters.windows import desktop, winapi                             # under test


def test_the_fonts_of_the_system_are_listed():
    # Catches: a list that stops at its first font, one with the proportional ones in it, or a callback the system
    # cannot call.
    families = asyncio.run(desktop.WinFontLister().monospace_families())     # as the settings ask
    print("fonts of one width:", families)                                   # part of the answer
    assert "Consolas" in families and "Courier New" in families              # both come with the system
    assert not {"Arial", "Segoe UI"} & set(families)                         # and these are not of one width


def test_what_would_run_is_refused(tmp_path):
    # Catches: a script opened by one click because its ending was compared in another case, or asked of the system in a
    # form it does not know.
    asked = {end: bool(winapi.AssocIsDangerous(end)) for end in (".exe", ".bat", ".lnk", ".py", ".txt")}  # a few
    print("the system itself calls dangerous:", asked)                       # part of the answer
    assert asked[".exe"] and asked[".bat"] and not asked[".txt"]             # it answers, both ways
    for name, wanted in (("a.txt", ""), ("README", desktop.BARE), ("a.PY", PROGRAM), ("a.lnk", PROGRAM), ("a.md", "")):
        (tmp_path / name).write_text("made up")                              # a plain file
        assert desktop.refusal(tmp_path / name) == wanted, name              # by its ending alone
