"""A person's hands and eyes on the third host: keys and presses given to the system as a keyboard and a mouse give
them; the whole screen in a picture; the windows as the system lists them and what stands at a place in one; the
processes, and the folder each stands in; what Explorer, the installer and a signature say of a file.

Asked of the system itself, by its documented calls (`https://learn.microsoft.com/en-us/windows/win32/api/`) and by the
PowerShell it ships. It loads on that system alone."""
from __future__ import annotations

import ctypes                                                                # the system's calls
import json                                                                  # PowerShell's answers
import os                                                                    # the environment it is given
import struct                                                                # a screen mode, a text in another process
import subprocess                                                            # PowerShell
import time                                                                  # a person's pace
from ctypes import wintypes                                                  # its types
from dataclasses import dataclass                                            # a window, a process
from pathlib import Path                                                     # files
from typing import Callable                                                  # what is done with the button down

UTF8 = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "  # its answers' code
PICTURE = ("Add-Type -AssemblyName System.Windows.Forms, System.Drawing; "
           "$all = [Windows.Forms.SystemInformation]::VirtualScreen; $own = New-Object Drawing.Bitmap $all.Width, $all.Height; "
           "[Drawing.Graphics]::FromImage($own).CopyFromScreen($all.X, $all.Y, 0, 0, $own.Size); $own.Save('{path}')")
TASKBAR = ("Add-Type -AssemblyName System.Drawing; $own = New-Object Drawing.Bitmap {width}, {height}; "
           "[Drawing.Graphics]::FromImage($own).CopyFromScreen({left}, {top}, 0, 0, $own.Size); $dots = 0; "
           "foreach ($x in 0..({width} - 1)) {{ foreach ($y in 0..({height} - 1)) {{ $at = $own.GetPixel($x, $y); "
           "if ([Math]::Abs($at.R - 0xe8) -lt 6 -and [Math]::Abs($at.G - 0x98) -lt 6 -and [Math]::Abs($at.B - 0x5c) -lt 6) "
           "{{ $dots += 1 }} }} }}; $large = New-Object Drawing.Bitmap (4 * {width}), (4 * {height}); "
           "$pen = [Drawing.Graphics]::FromImage($large); $pen.InterpolationMode = 'NearestNeighbor'; "
           "$pen.DrawImage($own, 0, 0, 4 * {width}, 4 * {height}); $large.Save('{path}'); $dots")  # `badge_sign.js`'s orange
KEYS = {"alt": 0x12, "shift": 0x10, "ctrl": 0x11, "win": 0x5B, "F4": 0x73, "F11": 0x7A, "Q": 0x51, "Z": 0x5A, "esc": 0x1B,
        "enter": 0x0D, "down": 0x28, "tab": 0x09, "V": 0x56}                 # codes
UP, LEFT_DOWN, LEFT_UP = 0x0002, 0x0002, 0x0004                              # a key let go; the mouse's button pressed, let go
PARTS = {1: "the page", 2: "the bar", 3: "the menu", 8: "minimise", 9: "maximise", 20: "close", 12: "the top edge",
         0: "nothing", -1: "an error", -2: "not this window"}                # `WM_NCHITTEST`'s answers that matter here
SIZES = ((1920, 1080), (1600, 900), (1440, 900), (1366, 768))                # a person's screens, the largest first
QUERY_AND_READ = 0x0410                                                      # `PROCESS_QUERY_INFORMATION | PROCESS_VM_READ`
QUERY_END, END, LOGOFF = 0x0011, 0x0016, 0x80000000                          # `WM_QUERYENDSESSION`, `WM_ENDSESSION`, signing out


@dataclass(frozen=True)
class Window:
    """A window that is drawn, as the system lists it."""
    handle: int                                                              # its number
    pid: int                                                                 # whose it is
    title: str                                                               # its words
    kind: str                                                                # its class
    box: tuple                                                               # left, top, right, bottom, on the screen


@dataclass(frozen=True)
class Process:
    """A process, as the system lists it."""
    pid: int                                                                 # its number
    parent: int                                                              # who started it
    program: str                                                             # its file
    line: str                                                                # how it was started


def powershell(script: str, limit_s: float = 180.0) -> str:
    """What PowerShell prints for `script`; its complaint is an error. It is the system's own, and it is not told where
    the newer one keeps its modules: this run is a child of that one, and its list names some that this one cannot load.
    On a machine that was busy its start alone took a minute."""
    env = {name: value for name, value in os.environ.items() if name.upper() != "PSMODULEPATH"}  # it makes its own
    ran = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", UTF8 + script],
                         capture_output=True, timeout=limit_s, env=env, creationflags=0x08000000)  # no window of its own
    said = ran.stdout.decode("utf-8", "replace").strip()                     # its answer
    if ran.returncode or (ran.stderr.strip() and not said):                  # it failed, or only complained
        raise OSError(f"PowerShell: {ran.stderr.decode('utf-8', 'replace').strip()[:800]}")  # its own words
    return said                                                              # as printed


def asked(script: str) -> object:
    """The same, for a script whose last value is an object: as Python reads it; None for none."""
    said = powershell(f"$all = {script}; if ($null -ne $all) {{ ConvertTo-Json -Compress -Depth 4 $all }}")  # as JSON
    return json.loads(said) if said else None                                # a list, a mapping, a text


class Desk:
    """The screen, the keyboard, the mouse."""

    def __init__(self):
        """The two libraries, their types where a number is wider than an `int`."""
        self.user, self.kernel = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
        self.user.SetProcessDPIAware()                                       # a place is a point of the screen, whatever its scale
        self.user.SendMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)  # a window's
        self.user.SendMessageW.restype = ctypes.c_ssize_t                    # signed: an error is below nought
        self.user.GetForegroundWindow.restype = wintypes.HWND                # a handle
        self.kernel.OpenProcess.restype = wintypes.HANDLE                    # another
        self.kernel.CloseHandle.argtypes = (wintypes.HANDLE,)                # the same
        self.kernel.ReadProcessMemory.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                                  ctypes.c_void_p)           # addresses

    # ---- the screen ---------------------------------------------------------------------------------------------
    def size(self) -> "tuple[int, int]":
        """The screen's width and height."""
        return self.user.GetSystemMetrics(0), self.user.GetSystemMetrics(1)  # in points

    def larger(self) -> "tuple[int, int]":
        """The largest of a person's usual screens that this machine gives; its size now."""
        for width, height in SIZES:                                          # the largest first
            mode = bytearray(220)                                            # `DEVMODEW`, all nought
            struct.pack_into("<H", mode, 68, len(mode))                      # its own size
            struct.pack_into("<I", mode, 72, 0x00080000 | 0x00100000)        # the width and the height are given
            struct.pack_into("<II", mode, 172, width, height)                # these
            if self.user.ChangeDisplaySettingsW((ctypes.c_char * 220).from_buffer(mode), 0) == 0:  # it has it
                break                                                        # enough
        time.sleep(1.0)                                                      # every window hears of it
        return self.size()                                                   # as it is now

    def picture(self, path: Path) -> Path:
        """The whole screen, as a person sees it."""
        path.parent.mkdir(parents=True, exist_ok=True)                       # the pictures' folder
        powershell(PICTURE.format(path=path))                                # drawn by the system
        return path                                                          # where it is

    # ---- the hands ----------------------------------------------------------------------------------------------
    def press(self, *names: str) -> None:
        """Keys held one after the other, then let go in the other order: `press("alt", "F4")`."""
        for name in names:                                                   # down
            self.user.keybd_event(KEYS[name], 0, 0, 0), time.sleep(0.06)     # held
        for name in reversed(names):                                         # up
            self.user.keybd_event(KEYS[name], 0, UP, 0), time.sleep(0.06)    # let go

    def switch(self) -> None:
        """The box of the sessions, by its key."""
        self.press("ctrl", "tab")                                            # held, pressed, let go

    def type(self, text: str) -> None:
        """A text, key by key, as this machine's keyboard has them."""
        for letter in text:                                                  # each
            found = self.user.VkKeyScanW(ord(letter))                        # its key, and whether Shift is held for it
            keys = ([KEYS["shift"]] if found & 0x100 else []) + [found & 0xFF]  # in that order
            for code in keys:                                                # down
                self.user.keybd_event(code, 0, 0, 0)                         # held
            for code in reversed(keys):                                      # up
                self.user.keybd_event(code, 0, UP, 0)                        # let go
            time.sleep(0.05)                                                 # a person's pace

    def point(self, x: int, y: int) -> None:
        """The mouse moved there."""
        self.user.SetCursorPos(int(x), int(y)), time.sleep(0.1)              # and seen there

    def click(self, x: int, y: int) -> None:
        """A press of the mouse at a place of the screen."""
        self.point(x, y)                                                     # there
        for what in (LEFT_DOWN, LEFT_UP):                                    # pressed, let go
            self.user.mouse_event(what, 0, 0, 0, 0), time.sleep(0.06)        # its button

    def carry(self, start: "tuple[float, float]", end: "tuple[float, float]", held: "Callable[[], None]") -> None:
        """The button pressed at `start`, the mouse moved to `end` in steps, `held()` called there, the button let go."""
        self.point(*start), self.user.mouse_event(LEFT_DOWN, 0, 0, 0, 0), time.sleep(0.2)  # onto it, pressed
        for step in range(1, 41):                                            # not in one leap
            at = [int(one + (other - one) * step / 40) for one, other in zip(start, end)]  # along the line
            self.user.SetCursorPos(*at), time.sleep(0.02)                    # moved with the button down
        time.sleep(0.4), held()                                              # what a person sees then
        self.user.mouse_event(LEFT_UP, 0, 0, 0, 0), time.sleep(0.3)          # let go

    # ---- the taskbar --------------------------------------------------------------------------------------------
    def icon_says(self, picture: Path) -> str:
        """Whether our sign stands over a button of the taskbar: no program is told what is on one, so its dots are looked
        for in a picture of the taskbar, which `picture` keeps enlarged; empty for none."""
        box = wintypes.RECT()                                                # where the taskbar is
        self.user.GetWindowRect(self.user.FindWindowW("Shell_TrayWnd", None), ctypes.byref(box))  # the system's own window
        picture.parent.mkdir(parents=True, exist_ok=True)                    # the pictures' folder
        dots = int(powershell(TASKBAR.format(left=box.left, top=box.top, width=box.right - box.left, height=box.bottom - box.top,
                                             path=picture)))                 # those in the colour of our disc
        return "a sign" if dots > 60 else ""                                 # the disc has some 150, less its number

    # ---- the windows --------------------------------------------------------------------------------------------
    def windows(self, pids: "set[int] | None" = None) -> "list[Window]":
        """The windows that are drawn, the nearest first; of these processes alone when they are given."""
        found: "list[Window]" = []                                           # as they are met

        def met(handle: int, _given: int) -> bool:
            if self.user.IsWindowVisible(handle):                            # drawn
                pid, title, kind = wintypes.DWORD(), ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(100)
                box = wintypes.RECT()                                        # where it stands
                self.user.GetWindowThreadProcessId(handle, ctypes.byref(pid))  # whose
                self.user.GetWindowTextW(handle, title, 300), self.user.GetClassNameW(handle, kind, 100)  # its words
                self.user.GetWindowRect(handle, ctypes.byref(box))           # on the screen
                found.append(Window(handle, pid.value, title.value, kind.value, (box.left, box.top, box.right, box.bottom)))
            return True                                                      # the next one
        self.user.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(met), 0)  # each
        return [window for window in found if pids is None or window.pid in pids]  # the ones asked for

    def in_front(self) -> int:
        """The window that has the keys."""
        return self.user.GetForegroundWindow() or 0                          # its number, or none

    def bring(self, window: Window) -> bool:
        """The window given the keys, as a press on it in the taskbar does; whether it has them."""
        if self.in_front() != window.handle:                                 # another one has them
            self.press("alt"), self.user.SetForegroundWindow(window.handle), time.sleep(0.4)  # a key first: then it may
        return self.in_front() == window.handle                              # as it is

    def called(self, title: str) -> "Window | None":
        """The window of the app with that title; None: there is none."""
        return next((one for one in self.windows() if one.title == title and one.kind.startswith("Chrome_WidgetWin")), None)

    def close_pressed(self, title: str) -> None:
        """The control that the system draws in the bar of the window with that title, pressed."""
        window = self.called(title)                                          # where it stands now
        self.bring(window), self.click(window.box[2] - 30, window.box[1] + 20)  # its last one

    def close_by_key(self, title: str) -> None:
        """The key that closes the window with that title, once it is in front."""
        self.bring(self.called(title)), self.press("alt", "F4")              # the system's own

    def corner(self, window: Window) -> "tuple[int, int]":
        """Where the window's page begins on the screen."""
        place = wintypes.POINT(0, 0)                                         # its own corner
        self.user.ClientToScreen(window.handle, ctypes.byref(place))         # on the screen
        return place.x, place.y                                              # in points

    def part(self, window: Window, x: int, y: int) -> str:
        """What the window says it has at a place of the screen: the system asks it the same before it acts."""
        said = self.user.SendMessageW(window.handle, 0x0084, 0, (int(y) << 16) | (int(x) & 0xFFFF))  # `WM_NCHITTEST`
        return PARTS.get(said, f"part {said}")                               # in words

    def session_over(self, window: Window) -> "list[int]":
        """The window told what every window is told when its person signs out: may the session end, then that it does;
        its answers. One that has not answered in five seconds is not waited for, as there."""
        said, ends = [], self.user.SendMessageTimeoutW                       # the two answers; a window's, with a bound
        ends.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM, wintypes.UINT, wintypes.UINT,
                         ctypes.POINTER(ctypes.c_size_t))                    # wide numbers
        for message, sure in ((QUERY_END, 0), (END, 1)):                     # in the system's order
            answer = ctypes.c_size_t(0)                                      # 1: it may
            ends(window.handle, message, sure, LOGOFF, 0x0002, 5000, ctypes.byref(answer))  # `SMTO_ABORTIFHUNG`
            said.append(answer.value)                                        # kept
        return said                                                          # both

    def maximised(self, window: Window) -> bool:
        """The window fills the screen."""
        return bool(self.user.IsZoomed(window.handle))                       # as the system has it

    # ---- the processes ------------------------------------------------------------------------------------------
    def processes(self, under: "Path | None" = None) -> "list[Process]":
        """Every process; those whose program lies under a folder when one is given."""
        rows = asked("@(Get-CimInstance Win32_Process | Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine)")
        found = [Process(row["ProcessId"], row["ParentProcessId"], row["ExecutablePath"] or "", row["CommandLine"] or "")
                 for row in rows]                                            # as listed
        root = "" if under is None else str(under).lower() + "\\"            # names have no case there
        return [process for process in found if process.program.lower().startswith(root)]  # the ones asked for

    def folder_of(self, pid: int) -> str:
        """The folder a process stands in, read where it keeps it itself: the system tells no other process's."""
        process = self.kernel.OpenProcess(QUERY_AND_READ, False, pid)        # to be read
        if not process:                                                      # gone, or not ours
            return f"not readable: {ctypes.WinError(ctypes.get_last_error())}"  # said
        try:
            about = (ctypes.c_void_p * 6)()                                  # `PROCESS_BASIC_INFORMATION`
            ctypes.WinDLL("ntdll").NtQueryInformationProcess(wintypes.HANDLE(process), 0, about, ctypes.sizeof(about), None)
            given = struct.unpack("<Q", self._read(process, about[1] + 0x20, 8))[0]  # what it was started with
            size, _most, place = struct.unpack("<HHxxxxQ", self._read(process, given + 0x38, 16))  # its folder's text
            return self._read(process, place, size).decode("utf-16-le")      # as it has it
        finally:
            self.kernel.CloseHandle(process)                                 # let go

    def _read(self, process: int, place: int, size: int) -> bytes:
        """`size` bytes of another process."""
        held = ctypes.create_string_buffer(size)                             # room for them
        if not self.kernel.ReadProcessMemory(process, place, held, size, None):  # not all of them
            raise ctypes.WinError(ctypes.get_last_error())                   # the system's words
        return held.raw                                                      # as they are


def signature(file: Path) -> object:
    """What the system says of a file's signature."""
    return asked(f"(Get-AuthenticodeSignature -LiteralPath '{file}' | Select-Object @{{n='status';e={{[string]$_.Status}}}}, "
                 "StatusMessage, @{n='signer';e={$_.SignerCertificate.Subject}})")  # three words of it


def shortcut(file: Path) -> object:
    """Where a shortcut leads, with what words, from which folder, and the name its window is grouped under."""
    return asked(f"(& {{ $s = (New-Object -ComObject WScript.Shell).CreateShortcut('{file}'); "
                 f"$i = (New-Object -ComObject Shell.Application).Namespace('{file.parent}').ParseName('{file.name}'); "
                 "[pscustomobject]@{ target = $s.TargetPath; words = $s.Arguments; folder = $s.WorkingDirectory; "
                 "icon = $s.IconLocation; name = $i.ExtendedProperty('System.AppUserModel.ID') } })")  # Explorer's own view


def who_may(folder: Path) -> str:
    """Who may do what in a folder, as the system lists it."""
    return subprocess.run(["icacls", str(folder)], capture_output=True, text=True, timeout=60).stdout.strip()  # each account
