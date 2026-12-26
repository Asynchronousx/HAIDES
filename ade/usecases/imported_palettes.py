"""A palette brought in from a file of the app's own format, a VS Code colour theme or a profile of the terminal: read,
checked, and written under a name of its own in `themes/`, where the settings list it. Nothing is applied here.
"""
from __future__ import annotations

import json                                                                  # a palette file
import posixpath                                                             # a file's name without its ending
from itertools import count                                                  # the numbers of a name that is taken

from ade.adapters.log import Log                                             # what was written, from where
from ade.adapters.settings_store import SettingsStore, StoreError            # the palette files; the file named
from ade.adapters.terminal_profiles import TerminalProfiles                  # the terminal's colour profiles
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.palette import ANSI_NAMES, BUILTIN, Palette, PaletteError, apply_limits, from_file  # a palette read
from ade.model.palette_import import (from_terminal_profile, from_vscode_theme, parse_profiles,  # two formats
                                      vscode_include)                        # and a theme's include
from ade.model.path_form import LINUX, inner, is_absolute, join, split, tidy  # a path's written forms
from ade.model.settings import IMPORT_MAX_BYTES                              # the largest file that is read
from ade.usecases.view import ViewHub                                        # which system's paths these are

IMPORT_SOURCES = ("file", "vscode", "profile")                               # the three sources of a palette
_NAME_CHARS = 180                                                            # an imported name, under the store's 200


def _theme_name(name: str, fallback: str) -> str:
    """An imported palette's file name: its own name, else `fallback` (a file's name, a profile's id), with no
    folder, hidden or control character; a built-in palette's name is marked, so an import never hides one."""
    for candidate in (name, fallback):                                       # the palette's name first
        clean = "".join(c for c in candidate if c.isprintable()).replace("/", "-").replace("\\", "-")  # one segment
        clean = clean.strip().lstrip(".").strip()[:_NAME_CHARS].strip()      # not hidden, not too long
        if clean:                                                            # something is left
            return f"{clean} (imported)" if clean in BUILTIN else clean      # never a built-in's name
    return "imported"                                                        # nothing usable in either


def _palette_file(palette: Palette, name: str) -> dict[str, object]:
    """A palette as the app's own file (`model.palette.from_file`'s format): what it states, never what is
    derived from it, so its limits are judged again each time it is read."""
    data: dict[str, object] = {"name": name, "kind": palette.kind, "ground": palette.ground, "text": palette.text,
                               "cursor": palette.cursor}                     # its own fields
    data.update(zip(ANSI_NAMES, palette.ansi))                               # the 16 by name
    if palette.roles:                                                        # roles the source stated outright
        data["roles"] = dict(palette.roles)                                  # kept as stated
    return data                                                              # written by the store


def _beside(path: str, include: str, host: str = LINUX) -> str:
    """The file a theme includes, read in the theme's own folder only; else `PaletteError` on `include`. `host`: the
    system whose paths these are."""
    folder = split(path, host)[0]                                            # the theme's folder
    target = tidy(join(folder, inner(include, host), host=host), host)       # as written, lexically
    if split(target, host)[0] != folder or barred(target, host, near=folder):  # another folder; a device's name
        raise PaletteError("include", f"{include!r} is not in the theme's own folder")  # refused before any read
    return target                                                            # followed once


class ImportedPalettes:
    """What a person brings in."""

    def __init__(self, store: SettingsStore, profiles: TerminalProfiles, hub: ViewHub, log: Log):
        """Nothing is read. `hub`: of its host."""
        self._store, self._profiles, self._hub, self._log = store, profiles, hub, log

    async def bring(self, source: str, value: str) -> str:
        """Import a palette from one of `IMPORT_SOURCES` and return its name: `file` and `vscode` read the one
        file `value` names (`store.read_import_file`, bounded; a theme's include followed once in the same
        folder), `profile` takes the profile whose id is `value`. The result is written with `store.write_theme`
        and listed; it is not applied.

        A path is absolute. The name is the palette's own (a VS Code theme's is its file's name, a profile's its
        visible name), marked when it is a built-in palette's. A palette kept already stands under the name it has, and
        another one of a name that is taken gets the next free one, `theme 2`: none is ever written over. A missing
        colour raises `PaletteError` naming it."""
        if source == "profile":                                              # one of the terminal's profiles
            palette, fallback = await self._profile_palette(value), value    # its id when it has no name
        elif source in IMPORT_SOURCES:                                       # a file of either format
            palette, fallback = self._file_palette(source, value)            # its file's name when it has none
        else:                                                                # the table checks the choice first
            raise ValueError(f"import-palette takes a source of {list(IMPORT_SOURCES)}, not {source!r}")
        apply_limits(palette)                                                # derived once: a palette that works
        name, there = self._own_name(palette, _theme_name(palette.name, fallback))  # a plain file name
        if not there:                                                        # else its file stands as it is
            self._store.write_theme(name, _palette_file(palette, name))      # `themes/<name>.json`, listed
        self._log.event("palette.imported", name=name, reason=source)        # what was written, from where
        return name                                                          # not applied

    def _own_name(self, palette: Palette, wanted: str) -> tuple[str, bool]:
        """The name an imported palette takes, and whether it stands there already: `wanted`, else `wanted 2`, `3`, … up
        to the first that holds the same palette or none. Two names that differ by their capitals are one file on some
        systems, and count as one here. A file that is no palette any more is taken too: a person may mend it."""
        kept = {name.casefold(): name for name in self._store.list_themes()}  # each file's own spelling
        same = _palette_file(palette, "")                                    # its colours, whatever it is called
        for number in count(1):                                              # ends at the first free one
            name = wanted if number == 1 else f"{wanted} {number}"
            taken = kept.get(name.casefold())
            if taken is None:                                                # free
                return name, False
            try:
                if {**self._store.read_theme(taken), "name": ""} == same:    # brought in before
                    return taken, True
            except StoreError:                                               # damaged: not this one
                continue

    def _file_palette(self, source: str, path: str) -> tuple[Palette, str]:
        """The palette of an import file (`file`: the app's format; `vscode`: a colour theme and its include),
        and the file's name for a palette that has none."""
        host, given = self._hub.host, path                                   # whose paths these are; as given
        path = inner(path, host)                                             # in the one form of a path
        if not is_absolute(path, host) or barred(path, host, near=path):     # no folder to read it from; a device
            raise ValueError(f"{given}: give the file's absolute path")      # refused before any read
        path = tidy(path, host)                                              # one spelling
        text = self._store.read_import_file(path, IMPORT_MAX_BYTES)          # bounded, as data
        stem = posixpath.splitext(split(path, host)[1])[0]                   # `open-dark.json` → `open-dark`
        if source == "file":                                                 # the app's own format
            try:
                data = json.loads(text)                                      # a palette file
            except ValueError as error:                                      # damaged
                raise PaletteError("palette", f"not a palette file: {error}") from error  # said
            return from_file(data), stem                                     # a missing colour named
        include = vscode_include(text)                                       # e.g. `./dark_vs.json`, or None
        beside = None if include is None else _beside(path, include, host)   # in its own folder, or refused
        included = None if beside is None else self._store.read_import_file(beside, IMPORT_MAX_BYTES)  # once
        return from_vscode_theme(text, stem, included), stem                 # its terminal colours

    async def _profile_palette(self, profile_id: str) -> Palette:
        """The palette of the terminal profile whose id is `profile_id`; one not listed raises `LookupError`, one
        with no colours of its own `PaletteError` with its reason."""
        raw = await self._profiles.dump_raw()                                # `dconf dump`, read-only
        listed = parse_profiles(raw) if raw is not None else ()              # none without dconf
        profile = next((p for p in listed if p.id == profile_id), None)      # the one asked for
        if profile is None:                                                  # not in the list
            raise LookupError(f"no terminal profile has the id {profile_id!r}")  # said
        return from_terminal_profile(profile)                                # refused when not importable
