"""What the second host says of itself, where the halves and the packages rely on it: its version and its screen, the
manual of `open`, the kinds of file its terminal takes, the ones it calls unsafe, two numbers of its headers. Read from
the machine by the programs it ships; each answer is a fact of the story, the long ones are files beside the pictures."""
from __future__ import annotations

import subprocess                                                            # a manual's plain text
from pathlib import Path                                                     # files

from tests.native.desk_macos import told                                     # one of the system's programs
from tests.native.said import Story                                          # what a step says

TERMINAL = "/System/Applications/Utilities/Terminal.app/Contents/Info.plist"  # the kinds of file it opens
TYPES = Path("/System/Library/CoreServices/CoreTypes.bundle/Contents")       # the system's own list of kinds
BROWSER = "defaults read com.apple.LaunchServices/com.apple.launchservices.secure LSHandlers | grep -B4 -A2 https"  # set
HEADERS = "System/Library/Frameworks/CoreText.framework/Headers"             # in the developer's kit


def manual(name: str) -> str:
    """A manual's page, as plain text."""
    page = subprocess.run(["man", name], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60).stdout
    return subprocess.run(["col", "-bx"], input=page, capture_output=True, text=True, timeout=60).stdout  # no overprinting


def looked_up(story: Story, out: Path) -> None:
    """Each of them, asked once; one that the machine does not have says so and stops nothing."""
    out.mkdir(parents=True, exist_ok=True)                                   # their folder
    for name, words in (("system", ("sw_vers",)), ("machine", ("uname", "-m")), ("shell", ("sh", "-c", "echo $SHELL $HOME")),
                        ("screen", ("osascript", "-e", 'tell application "Finder" to get bounds of window of desktop')),
                        ("the browser for addresses", ("sh", "-c", BROWSER))):  # when one was chosen
        story.fact(name, told(*words)[:600])                                 # short ones
    kit = told("xcrun", "--show-sdk-path").splitlines()[0]                   # the developer's kit of this machine
    story.fact("its headers", told("grep", "-rnE", "MonoSpace|kCFNumberSInt64Type|kCFStringEncodingUTF8 ", f"{kit}/{HEADERS}",
                                   f"{kit}/System/Library/Frameworks/CoreFoundation.framework/Headers/CFNumber.h",
                                   f"{kit}/System/Library/Frameworks/CoreFoundation.framework/Headers/CFString.h")[:1500])
    (out / "man-open.txt").write_text(manual("open"), encoding="utf-8")      # every word of it
    for name, words in (("terminal-types.json", ("plutil", "-extract", "CFBundleDocumentTypes", "json", "-o", "-", TERMINAL)),
                        ("coretypes-files.txt", ("find", str(TYPES), "-maxdepth", "3", "-not", "-name", "*.icns")),
                        ("coretypes-system.txt", ("plutil", "-p", str(TYPES / "Resources" / "System"))),
                        ("installer-types.json", ("plutil", "-extract", "CFBundleDocumentTypes", "json", "-o", "-",
                                                  "/System/Library/CoreServices/Installer.app/Contents/Info.plist"))):
        (out / name).write_text(told(*words), encoding="utf-8")              # whole
