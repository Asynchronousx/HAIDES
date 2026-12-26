"""What differs between the systems in the key map (`model.keymap`), as data alone: the modifiers a chord may carry, the
chords of the default map that take another main key, the chords no map is given there, and the ones that paste in a
terminal. Pure.

The second system's main key is Meta, the one marked with a looped square: what Ctrl does to this window elsewhere, Meta
does there. Three chords stay on Ctrl, because the system has the other for itself: `ctrl+q` (`meta+q` quits a program),
`ctrl+tab` (`meta+tab`, the next program) and ``ctrl+` `` (``meta+` ``, the program's next window). The third's main key
is Ctrl, as the first's; Meta there is the key with the window mark, the system's alone, and no chord carries it.

`SYSTEM` holds the chords the window manager answers itself: one bound here would be dead, without a word. `NEEDED` holds
the ones a terminal or a text field lives on: a chord the window keeps wherever the focus is would take it from both. The
first system has neither: a map kept there is checked as it always was.

`PASTES` names those of them that paste in that system's own terminals, whatever program runs there: in a session's
terminal they are the page's, and their text reaches the program as a paste. The first system has none: `ctrl+v` is the
program's there (a picture is pasted by it). Nor has the second: `meta+v` is a menu's, and no key of the page.

Sources, each chord read there: Apple, «Mac keyboard shortcuts» and «Keyboard shortcuts in Terminal on Mac»; Microsoft,
«Keyboard shortcuts in Windows», «CTRL+C and CTRL+BREAK signals», Windows Terminal's own `defaults.json`; Visual Studio
Code, «Markdown and Visual Studio Code» (a file's two views).
"""
from __future__ import annotations

from typing import Mapping                                                   # tables by system

from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names

_THREE = ("ctrl+", "alt+", "shift+")                                         # the modifiers every system's chords have
MODIFIERS: Mapping[str, tuple[str, ...]] = {                                 # in this order, each at most once
    LINUX: _THREE, WINDOWS: _THREE, MACOS: ("meta+", *_THREE)}               # Meta first, where it is the main key
MAIN_KEY: Mapping[str, str] = {                                              # a default chord → the second system's
    "ctrl++": "meta++", "ctrl+=": "meta+=", "ctrl+-": "meta+-", "ctrl+0": "meta+0",  # zoom, as its terminal's own
    "ctrl+shift+s": "meta+shift+s",                                          # the shell's chord every layout types
    "ctrl+shift+v": "meta+shift+v"}                                          # a file's two views, as VS Code there
SYSTEM: Mapping[str, frozenset[str]] = {                                     # never reach a program
    LINUX: frozenset(),                                                      # as it always was
    WINDOWS: frozenset({"alt+tab", "ctrl+alt+tab", "alt+esc",                # the windows, one after the other
                        "ctrl+esc", "ctrl+shift+esc"}),                      # Start, the task manager
    MACOS: frozenset({"meta+tab", "meta+`", "ctrl+up", "ctrl+down",          # the programs, the windows
                      "meta+q", "meta+w", "meta+alt+w", "meta+h", "meta+alt+h", "meta+m", "meta+alt+m",  # quit, close,
                      "meta+alt+esc", "meta+shift+q", "meta+ctrl+q", "meta+ctrl+f",  # hide, minimise; force quit, log
                      "meta+shift+3", "meta+shift+4", "meta+shift+5"})}      # out, lock, full screen; the screen's image
PASTES: Mapping[str, tuple[str, ...]] = {                                    # the page's, in a session's terminal
    LINUX: (), WINDOWS: ("ctrl+v", "ctrl+shift+v"), MACOS: ()}               # both paste in its terminal
NEEDED: Mapping[str, frozenset[str]] = {                                     # never the window's own
    LINUX: frozenset(),                                                      # as it always was
    WINDOWS: frozenset({"ctrl+c", "ctrl+x", "ctrl+z", "ctrl+a",              # interrupt; copy, cut, undo, all
                        "ctrl+shift+c", *PASTES[WINDOWS]}),                  # its terminal's copy, and its pastes
    MACOS: frozenset({"ctrl+c", "meta+.",                                    # interrupt, typed two ways
                      "meta+c", "meta+v", "meta+x", "meta+z", "meta+a"})}    # copy, paste, cut, undo, all
