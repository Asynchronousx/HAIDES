"""The second host's desktop where windows may open (`macos.browser`, `macos.desktop`, `macos.default_app`): an address in
the person's browser, a file shown in its folder, a document opened with its program, a script that can run, a file that
leads to a program, an alias. On a machine that is thrown away afterwards; each check says what the system itself does with
the same file, which is why the half refuses it or opens it as text."""
import base64                                                                # a picture of one point
import plistlib                                                              # how that system writes its lists
import time                                                                  # a program needs a moment
from pathlib import Path                                                     # what is opened

import pytest                                                                # an expected error; one case per name

from ade.adapters.default_app import PROGRAM, DefaultAppError                # the refusal's words
from ade.adapters.macos import browser, default_app, desktop                 # under test
from tests.native.asked import Asked                                         # a page on this machine that notes who came
from tests.native.desk_macos import script, told                             # what the system's own programs say

SAYS = "#!/bin/sh\necho ran > '{mark}'\n"                                    # a script that leaves a mark when it runs
WINDOWS = 'tell application "System Events" to get name of windows of (processes whose background only is false)'  # all
HOLDS = """set said to ""
tell application "System Events"
repeat with one in (processes whose background only is false)
repeat with window_ in windows of one
if name of window_ contains "{name}" then set said to said & (name of one) & " "
end repeat
end repeat
end tell
return said"""                                                              # whose window it is
PICTURE = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
PROGRAM_HERE = "/System/Applications/Calculator.app"                         # a program every one of them has
PLIST = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
         '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict><key>URL</key><string>{url}</string>'
         '</dict></plist>\n')                                                # how that system writes a place
SHORTCUT = "[InternetShortcut]\nURL={url}\n"                                # how another system writes one
LEADS = {"x.webloc": PLIST, ".webloc": PLIST, "x.inetloc": PLIST, "x.url": SHORTCUT}  # each leads to an address
TYPES = Path("/System/Library/CoreServices/CoreTypes.bundle/Contents/Info.plist")  # the system's own kinds of files


def shown(name: str, bound_s: float = 25.0) -> str:
    """The windows of every program, as soon as one has `name` in its title, or at the bound."""
    end = time.monotonic() + bound_s                                         # bounded
    while (said := script(WINDOWS)) is not None and name not in said and time.monotonic() < end:  # not there yet
        time.sleep(0.5)                                                      # a pause
    return said                                                              # their titles


def test_an_address_reaches_the_persons_browser():
    # Catches: an address that opens nothing, or one cut at a sign that a shell reads.
    with Asked() as page:                                                    # on this machine alone
        browser.open_default(page.address + "made-up?a=1&b=2")               # an address clicked in the packaged window
        came = page.wait(60)                                                 # a browser's first start takes long
    print("a browser asked for:", came)                                      # part of the answer
    assert came and came[0][0] == "/made-up?a=1&b=2"                         # whole


def test_a_file_is_shown_in_its_folder(tmp_path):
    # Catches: a file opened instead of shown, a folder that is a program started, or a missing one said to be shown.
    path = tmp_path / "x.app" / "a file.txt"                                 # in a folder with a program's name
    path.parent.mkdir(), path.write_text("made up")                          # what is shown
    files, begun = desktop.MacFileManager(str(tmp_path)), time.monotonic()   # from here
    assert files.reveal(path) == "item"                                      # selected
    print(f"shown in {time.monotonic() - begun:.2f} s")                      # part of the answer
    time.sleep(2)                                                            # its window is drawn
    print("Finder has selected:", script('tell application "Finder" to get POSIX path of ((item 1 of (get selection)) as alias)'))
    assert files.reveal(path.parent / "gone") == "folder"                    # its folder, shown in its own
    print("and then:", script('tell application "Finder" to get POSIX path of ((item 1 of (get selection)) as alias)'))


def opened(path: Path) -> str:
    """The file opened as Files opens it: "" when it was, or why it was not."""
    try:
        default_app.MacDefaultApp().open(path)                               # under test
    except DefaultAppError as error:                                         # refused
        return str(error)                                                    # its words
    return ""                                                                # handed over


def test_a_document_opens_in_its_program_and_a_text_in_the_editor(tmp_path):
    # Catches: an opener that starts nothing, one that waits for the program to end, a picture shown as text, or a text
    # that nobody opens.
    (tmp_path / "made-up-picture.png").write_bytes(PICTURE)                  # a document
    (tmp_path / "made-up-text.txt").write_text("made up")                    # a plain text
    begun = time.monotonic()                                                 # from here
    assert opened(tmp_path / "made-up-text.txt") == ""                       # given to the editor
    took = time.monotonic() - begun                                          # it came back
    said = shown("made-up-text")                                             # its window
    print(f"opened in {took:.2f} s; windows: {said}")                        # part of the answer
    assert took < 5 and "made-up-text" in said                               # not waited for; there
    assert opened(tmp_path / "made-up-picture.png") == ""                    # given to its own program
    said = shown("made-up-picture")                                          # its window
    print("a picture, in", script(HOLDS.format(name="made-up-picture")) or "no window", "of", said)  # whose it is
    assert "made-up-picture" in said                                         # there
    for name in ("README", ".gitignore", "Makefile", "a.madeup", "x.py", "x.html", "x.svg"):  # every kind of text
        (tmp_path / name).write_text("made up")                              # a plain file
        assert opened(tmp_path / name) == "", name                           # none is refused
        assert name in shown(name), name                                     # and each has a window


@pytest.mark.parametrize("name", ["pre-commit", "x.sh", "x.command", "x.tool", "x.terminal", "x.py", "x.applescript"])
def test_a_script_is_never_run_by_opening_it(tmp_path, name):
    # Catches: a hook or a `.command` of a checkout that runs on one click.
    path, mark, itself = tmp_path / name, tmp_path / "ran-by-us.txt", tmp_path / "ran-by-itself.txt"  # its marks
    path.write_text(SAYS.format(mark=mark)), path.chmod(0o755)               # it can run
    words = opened(path)                                                     # as Files opens it
    said = shown(name)                                                       # where it is shown
    time.sleep(3)                                                            # as long as it needs
    ran = mark.exists()                                                      # by the half
    other = tmp_path / f"plain-{name}"                                       # the same file, opened by the system alone
    other.write_text(SAYS.format(mark=itself)), other.chmod(0o755)           # it can run too
    answer = told("/usr/bin/open", str(other))                               # as a double press opens it
    time.sleep(5)                                                            # as long as it needs
    print(f"{name}: {words or 'opened as text'}; windows: {said}; it ran: {ran}; the system alone: {answer or 'opened'}, "
          f"it ran: {itself.exists()}")                                      # both
    assert not ran and not words and name in said                            # never by us; its text is shown


@pytest.mark.parametrize("name, text", LEADS.items(), ids=list(LEADS))
def test_a_file_that_leads_to_an_address_is_refused(tmp_path, name, text):
    # Catches: a location file of a checkout that opens an address on one click. The system is asked for the text editor
    # afterwards, on the same file: whether it goes there all the same is why nothing is asked of it.
    with Asked() as page:                                                    # on this machine alone
        (tmp_path / name).write_text(text.format(url=f"{page.address}led"))  # leads there
        words = opened(tmp_path / name)                                      # as Files opens it
        time.sleep(3)                                                        # as long as a browser that runs needs
        ours = list(page.came)                                               # who came by it
        answer = told("/usr/bin/open", "-t", str(tmp_path / name))           # the editor asked for, by the system alone
        came = page.wait(10)                                                 # who came by that
    print(f"{name}: {words or 'opened'}, the address asked for: {ours}; `open -t` alone: {answer or 'opened'}, the address "
          f"asked for: {came}")                                              # both
    assert words == default_app.UNOPENED_TYPE and not ours                   # nothing was asked


def test_a_file_that_leads_to_a_program_is_refused(tmp_path):
    # Catches: a location file of a checkout that starts a program of this disk on one click.
    ran = lambda: bool(told("pgrep", "-x", "Calculator").strip("[code 1] "))  # noqa: E731 - the program it names
    told("pkill", "-x", "Calculator"), time.sleep(1)                         # none before
    (tmp_path / "x.fileloc").write_text(PLIST.format(url=f"file://{PROGRAM_HERE}"))  # leads there
    words = opened(tmp_path / "x.fileloc")                                   # as Files opens it
    time.sleep(3)                                                            # as long as a program needs
    followed = ran()                                                         # by the half
    answer = told("/usr/bin/open", str(tmp_path / "x.fileloc"))              # as a double press opens it
    time.sleep(4)                                                            # as long as a program needs
    print(f"x.fileloc: {words or 'opened'}, followed: {followed}; the system alone: {answer or 'opened'}, followed: {ran()}")
    told("pkill", "-x", "Calculator")                                        # ended
    assert words == default_app.UNOPENED_TYPE and not followed               # nothing was asked


def test_every_kind_of_location_that_the_system_knows_is_refused():
    # Catches: an ending that the system follows and the half does not know.
    known = plistlib.loads(TYPES.read_bytes())                               # what the system declares of files
    kinds = [kind for key in ("UTExportedTypeDeclarations", "UTImportedTypeDeclarations") for kind in known.get(key, [])]
    led = {kind["UTTypeIdentifier"]: kind.get("UTTypeTagSpecification", {}).get("public.filename-extension", []) for kind in kinds
           if "location" in kind["UTTypeIdentifier"] or "shortcut" in kind["UTTypeIdentifier"]}  # by its own name
    print(f"{len(kinds)} kinds of files; the locations:", led)               # part of the answer
    ends = {f".{end}".lower() for named in led.values() for end in ([named] if isinstance(named, str) else named)}  # one, or a list
    assert ends and ends <= set(default_app.LEADING), sorted(ends - set(default_app.LEADING))  # each is known


def test_an_alias_made_by_the_system_is_not_followed(tmp_path):
    # Catches: an alias in a checkout, named like a document, that starts the program it leads to.
    said = script(f'tell application "Finder" to make new alias file at (POSIX file "{tmp_path}" as alias) to '
                  f'(POSIX file "{PROGRAM_HERE}" as alias) with properties {{name:"report.pdf"}}')  # the system's own
    made = tmp_path / "report.pdf"                                           # where it is
    print("made:", said, made.read_bytes()[:12], told("xattr", "-px", "com.apple.FinderInfo", str(made)))  # its two signs
    assert opened(made) == PROGRAM                                           # refused
    made.rename(tmp_path / "again.txt"), told("xattr", "-c", str(tmp_path / "again.txt"))  # its bytes alone left
    assert opened(tmp_path / "again.txt") == PROGRAM                         # known by them too
