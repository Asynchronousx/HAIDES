"""The installer of the third host as a person meets it: opened from Explorer, where it puts the app, what it adds to the
Start menu and to the list of programs, who may write in the installed folder; and what is left once the app is removed."""
from __future__ import annotations

import os                                                                    # Explorer's way to open a file; the account's folders
import shutil                                                                # another copy of the installer
import subprocess                                                            # the remover; whoever opens a file beside this run
import sys                                                                   # this interpreter
import time                                                                  # the bounds
import zipfile                                                               # the archive
import zlib                                                                  # a file's sum, as the archive writes it
from pathlib import Path                                                     # files

from tests.native import desk_windows                                        # the hands and the eyes
from tests.native.said import NotSo, Story                                   # what a step says

PROGRAMS = Path(os.environ.get("LOCALAPPDATA", ""), "Programs")              # where one person's programs are put
MENU = Path(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")  # their Start menu
LISTED = ("@(Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*', "
          "'HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*' -ErrorAction SilentlyContinue | "
          "Where-Object DisplayName -like '{name}*' | Select-Object DisplayName, DisplayVersion, Publisher, InstallLocation, "
          "UninstallString, QuietUninstallString, EstimatedSize, PSParentPath)")  # the list of programs
WELCOME = ("$e = 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer'; "
           "'SmartScreenEnabled: ' + (Get-ItemProperty $e -ErrorAction SilentlyContinue).SmartScreenEnabled; "
           "$p = 'HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\System'; "
           "'EnableSmartScreen: ' + (Get-ItemProperty $p -ErrorAction SilentlyContinue).EnableSmartScreen; "
           "Get-MpComputerStatus -ErrorAction SilentlyContinue | Select-Object SmartAppControlState, RealTimeProtectionEnabled, "
           "AMServiceEnabled | ConvertTo-Json -Compress; "
           "(Get-CimInstance Win32_OperatingSystem).Caption + ' ' + (Get-CimInstance Win32_OperatingSystem).Version")
KEYS = ("@(Get-ChildItem 'HKCU:\\Software', 'HKCU:\\Software\\Classes', 'HKCU:\\Software\\Classes\\AppUserModelId' "
        "-ErrorAction SilentlyContinue | Where-Object Name -match '{name}|{app_id}' | Select-Object -ExpandProperty Name)")
BOUND_S = 120.0                                                              # the installer's whole work
OPENS = "import os, sys; os.startfile(sys.argv[1])"                          # as a double press does, in a program of its own


def installed(story: Story, desk: desk_windows.Desk, setup: Path, pictures: Path, name: str) -> Path:
    """The installer opened as a double press opens it; the folder it put the app in. The app starts by itself then."""
    begun, shots = time.monotonic(), 0                                       # from here
    os.startfile(setup)                                                      # Explorer's own way
    while time.monotonic() - begun < BOUND_S:                                # until the app's own window is drawn
        rows = {process.pid: process.program for process in desk.processes()}  # every program
        drawn = [window for window in desk.windows() if window.title and rows.get(window.pid)]  # with a title
        if shots < 3 and any(rows[window.pid].lower() == str(setup).lower() for window in drawn):  # the installer's
            desk.picture(pictures / f"install-{shots}-screen.png")           # what it shows
            shots += 1                                                       # a few of them
        for window in drawn:                                                 # the app's
            program = Path(rows[window.pid])                                 # whose it is
            if program.name == f"{name}.exe" and PROGRAMS in program.parents:  # put there, and started
                story.fact("installed and started after, in seconds", round(time.monotonic() - begun, 1))  # said
                return program.parent                                        # the folder
        time.sleep(0.3)                                                      # a pause
    raise NotSo(f"the installer brought no window of the app: {desk.windows()}")  # what there is


def entries(name: str) -> "list[Path]":
    """The app's entries in the Start menu."""
    return [link for link in MENU.rglob("*.lnk") if name.lower() in link.name.lower()]  # by its name


def looked_at(story: Story, desk: desk_windows.Desk, folder: Path, name: str) -> None:
    """What the installer has made, asked of the system."""
    story.fact("the installed folder", str(folder))                          # one person's own
    story.fact("who may do what in it", desk_windows.who_may(folder))        # each account
    story.fact("in the list of programs", desk_windows.asked(LISTED.format(name=name)))  # one entry, this person's
    links = entries(name)                                                    # in the Start menu
    story.fact("shortcuts", {str(link): desk_windows.shortcut(link) for link in links})  # where each leads
    story.fact("in the Start menu", desk_windows.asked(f"@(Get-StartApps | Where-Object Name -like '{name}*')"))  # as shown
    if len(links) != 1:                                                      # none, or one too many
        raise NotSo(f"one entry of the Start menu was wanted: {links}")      # said
    if copies := [str(path) for path in PROGRAMS.parent.glob(f"{name}*updater*")]:  # the builder's own habit
        raise NotSo(f"the installer keeps a copy of itself: {copies}")       # it would stay after the removal


def from_the_menu(name: str) -> None:
    """The app opened by its entry in the Start menu, as a press on it does."""
    os.startfile(next(MENU.rglob(f"{name}.lnk")))                            # Explorer's own way


def archive_looked_at(story: Story, archive: Path, folder: Path) -> None:
    """The archive's files against the unpacked app's: the same names, the same bytes."""
    with zipfile.ZipFile(archive) as held:                                   # as it is given
        inside = {entry.filename: entry.CRC for entry in held.infolist() if not entry.is_dir()}  # each file's sum
    there = {path.relative_to(folder).as_posix(): zlib.crc32(path.read_bytes()) for path in folder.rglob("*") if path.is_file()}
    top = {name.partition("/")[0] for name in inside}                        # what a person sees when it is opened
    story.fact("the archive", {"files": len(inside), "at its top": sorted(top)[:12], "bytes": archive.stat().st_size})  # said
    if inside != there:                                                      # one more, one less, another content
        raise NotSo(f"the archive is not the unpacked app: {sorted(set(inside.items()) ^ set(there.items()))[:10]}")  # said


def welcomed(story: Story, desk: desk_windows.Desk, setup: Path, pictures: Path) -> None:
    """The installer marked as a browser marks what it brings, and opened: what this system says, and how it is set."""
    copy = Path.home() / "Downloads" / setup.name                            # where a browser puts it
    copy.parent.mkdir(exist_ok=True), shutil.copy2(setup, copy)              # another copy
    Path(f"{copy}:Zone.Identifier").write_text("[ZoneTransfer]\r\nZoneId=3\r\n", encoding="ascii")  # «the internet»
    story.fact("how the system is set", desk_windows.powershell(WELCOME))    # the filter, the older warning, the control
    asks = subprocess.Popen([sys.executable, "-c", OPENS, str(copy)], stdin=subprocess.DEVNULL)  # it waits for the answer
    time.sleep(8.0), desk.picture(pictures / "90-downloaded-screen.png")     # what the system says
    rows = {process.pid: process.program for process in desk.processes()}    # every program
    story.fact("on the screen", [f"{rows.get(window.pid, '?')}: {window.title}" for window in desk.windows() if window.title])
    story.fact("whoever opened it waits for an answer", asks.poll() is None)  # a box of the system's stands there
    desk.press("esc"), time.sleep(2.0)                                       # its answer that changes nothing
    desk.picture(pictures / "91-downloaded-after-screen.png")                # nothing of it, or what it began
    if asks.poll() is None:                                                  # still waiting for a person
        asks.kill()                                                          # this run's own


def left_behind(story: Story, name: str, app_id: str) -> None:
    """Every folder and file of the account, one level down, that carries the app's name, and its keys of the registry:
    what a person finds after they have done with the app, whichever way they had it."""
    places = [Path(os.environ[variable]) for variable in ("LOCALAPPDATA", "APPDATA", "TEMP", "USERPROFILE")]  # the account's
    story.fact("in the account's folders", sorted({str(path) for place in places for path in place.glob("*")
                                                   if name.lower() in path.name.lower()}))  # by its name
    story.fact("in the account's registry", desk_windows.asked(KEYS.format(name=name, app_id=app_id)))  # by either


def left_of(folder: Path, name: str) -> "dict[str, list]":
    """What there is of the app, in the order in which the remover takes it away: its folder, its entries in the Start menu,
    its entry in the list of programs. An empty list for each that is gone."""
    files = [str(folder), *sorted(str(path) for path in folder.rglob("*"))[:40]] if folder.exists() else []  # some of them
    listed = desk_windows.asked(LISTED.format(name=name)) or []              # the list, asked of the registry
    return {"the installed folder": files, "shortcuts": [str(link) for link in entries(name)], "in the list of programs": listed}


def removed(story: Story, desk: desk_windows.Desk, folder: Path, name: str, data: Path) -> None:
    """The app removed as the list of programs removes it; what stays."""
    entry = desk_windows.asked(LISTED.format(name=name))                     # as the installer wrote it
    row = entry[0] if isinstance(entry, list) else entry                     # the one
    subprocess.run(row["QuietUninstallString"] or row["UninstallString"], timeout=BOUND_S)  # its own line, whole
    began, end = time.monotonic(), time.monotonic() + BOUND_S                # it goes on in a process of its own
    while any((left := left_of(folder, name)).values()) and time.monotonic() < end:  # until nothing of the app is there
        time.sleep(0.5)                                                      # a pause
    story.fact("left after the removal", {
        **left,                                                              # each of the three
        "what the app wrote": sorted(str(path.relative_to(data)) for path in data.rglob("*"))[:60] if data.exists() else "none",
        "still running": [process.program for process in desk.processes(folder)],  # by name
        "the remover itself": [process.line for process in desk.processes() if "~nsu" in process.line],  # its copy, at work
        "seconds": round(time.monotonic() - began, 1)})                      # it took, or was waited for
    if any(left.values()):                                                   # something of the app is left
        raise NotSo("the removal left a part of the app")                    # said above
