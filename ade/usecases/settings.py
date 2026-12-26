"""Palette, font, size and the other settings. Every change is checked by the pure models, written by the store, and
put into the pushed tree; what a person wrote in the file meanwhile counts from the same change on.

A file that cannot be used at start (damaged, or holding a refused value) never stops the start: its part takes
the defaults, and the problem is logged (`settings.problem`) with the store's or the model's own words, and pushed
in `settings.problems` (the page says it) until a change writes the settings whole again.
"""
from __future__ import annotations

import json                                                                  # a refused file's raw text
from dataclasses import asdict, replace                                      # settings ↔ a stored mapping
from typing import Mapping, Protocol                                                   # what was left out of a file

from ade.adapters.font_lister import FontLister                              # the installed monospace families
from ade.adapters.log import Log                                             # events
from ade.adapters.settings_store import SettingsStore, StoreError            # settings, keys, palette files
from ade.adapters.terminal_profiles import ProfilesError, TerminalProfiles   # the terminal's colour profiles
from ade.model.control import ANY, PICKED                                    # who may lead: any session, or a picked one
from ade.model.file_views import VIEWS                                       # formatted, or its text
from ade.model.keymap import KeymapError, default_keys, window_chords        # the key map of a first start; kept chords
from ade.model.keymap import kept as kept_keys                               # a kept key map, and what it lost
from ade.model.palette import BUILTIN, Palette, PaletteError, apply_limits, from_file  # the derived colours; a file read
from ade.model.palette_import import parse_profiles                          # the profiles that can be brought in
from ade.model.settings import (CONTROL, DEFAULTS, HEADED, LOGO, PERSON_ONLY, SettingError, Settings, named_now,  # the
                                stored, to_keep, validate, with_by_hand, zoom_step)  # shape, its limits; its step
from ade.model.source import Capabilities                                    # a start's choices
from ade.model.state import Problem, settings_state                          # the settings as the page takes them
from ade.model.terminal_font import NoTerminalFont, terminal_font            # the terminal's own font
from ade.usecases.imported_palettes import ImportedPalettes                  # a palette from somewhere else
from ade.usecases.view import ViewHub                                        # where the settings are pushed

_PROBLEM_KIND = "settings"                                                   # a `Problem`'s kind for these files
_WHOLE, _SECONDS = ("cap",), ("quiet_seconds",)                              # person-only settings by type
_SWATCHES = ("purple", "blue", "green", "yellow", "orange", "red")           # the panel's six squares
_NOTES = {"haides": "Ink and teal flame", "haides-light": "Ink and teal flame, light", "dark": "Monokai",
          "light": "neutral, generic"}                                       # where each built-in palette comes from
RAISED = ("settings.json lets any session lead the others. That counts only when it is pressed in Settings: until then "
          "one that you pick leads.")                                        # said of a file that a hand has changed so
NAMED = 5                                                                    # lines of a file named in one message
_ASIDE_WORDS = ". A change keeps the file as found beside it, as settings.json.refused-<time>"  # the form: none kept yet


def _left_out(out: Mapping[str, str], what: str) -> str:
    """What was left out of a kept file, in one message: how many lines, why (the first `NAMED`), and that the rest
    stands. `what`: what one line of it is called."""
    count, reasons = len(out), list(out.values())                            # in the file's order
    more = f"; and {count - NAMED} more" if count > NAMED else ""            # the panel is no list of a whole file
    return (f"{count} {what}{'s were' if count > 1 else ' was'} left out, every other one is as you set it: "
            f"{'; '.join(reasons[:NAMED])}{more}")


def _command_names() -> frozenset[str]:
    """Every name of the command table, read from the five families' `SPECS`: the table enters each family's
    `SPECS` whole (`tests/usecases/test_command_names.py`), so these are `Table.names()`. Imported here, at the
    call, because `commands.arrange` imports this module."""
    from ade.usecases.commands import FAMILIES                               # the table's registration list
    return frozenset(spec.name for family in FAMILIES for spec in family.SPECS)  # the table's names


def _from_text(name: str, value: object) -> object:
    """A person-only setting's value as its type: the `setting` command sends text (`""` is no cap). Text that
    is no number stays text, for `model.settings.validate` to refuse by name."""
    if not isinstance(value, str):                                           # a number already
        return value                                                         # checked as it is
    text = value.strip()                                                     # what was typed
    if name == "cap" and not text:                                           # left empty
        return None                                                          # no cap
    try:
        return int(text) if name in _WHOLE else float(text) if name in _SECONDS else text  # by type
    except ValueError:                                                       # not a number
        return value                                                         # refused by the model, named


class Pressed(Protocol):
    """The mark that a person pressed «any session may lead» in the window (`adapters/lead_file`)."""

    def pressed(self) -> bool:
        """Whether it is there."""

    def keep_press(self, there: bool) -> None:
        """Put it there, or take it away. `OSError` when the disk refuses."""


class SettingsService:
    """The settings as they are now, and the one way to change them."""

    def __init__(self, store: SettingsStore, fonts: FontLister, profiles: TerminalProfiles, hub: ViewHub, log: Log,
                 can: Capabilities):
        """Starts from the defaults; `load` reads what was stored. `can`: what the default source offers, whose models
        and efforts are pushed as a start's choices."""
        self._store, self._fonts, self._profiles, self._hub, self._log = store, fonts, profiles, hub, log
        self._can = can                                                      # read at each push
        self._imports = ImportedPalettes(store, profiles, hub, log)          # what a person brings in
        self._settings = self._in_file = DEFAULTS                            # until `load`; as the file has them
        self._palette: Palette | None = None                                 # derived by `load` and `set_palette`
        self._problems: dict[str, Problem] = {}                              # part → what `load` could not use
        self.folder_dialog = False                                           # set by the launcher after its check
        self._flat = LOGO                                                    # how the list last looked without headings
        self._unstored: frozenset[str] = frozenset()                         # `font`, `size` absent from the kept file
        self._mark: Pressed | None = None                                    # None: nothing keeps it, and the file counts
        self._terminal_family: str | None = None                             # the terminal's own family, once read

    def use_mark(self, mark: Pressed | None) -> None:
        """Where the person's press for `any` is kept (the launcher's, before `load`)."""
        self._mark = mark

    def load(self) -> None:
        """At start: `store.load_settings()` through `model.settings.validate`, `store.load_keys()` through
        `model.keymap.validate`, the palette through `model.palette.from_file`, `derive` and `apply_limits`; then
        `hub.put("settings", …)` and `hub.put("keys", …)`. A file that fails its check is reported in the log and
        the defaults apply.

        Each part falls back alone: a damaged key map leaves the settings as kept, a palette that cannot be read
        leaves the other settings. The layout is the hub's (`ViewHub.restore`, called right after this)."""
        self._problems = {}                                                  # this start's
        self._settings = self._not_raised(self._kept_settings())             # or the defaults, said
        self._palette = self._kept_palette()                                 # or the default palette, said
        keys = self._kept_keys()                                             # or the default map, said
        self._push()                                                         # the settings as the page takes them
        self._hub.put("keys", keys)                                          # the checked key map
        self._hub.put("window_keys", window_chords(keys))                    # its chords kept from the session

    def get(self) -> Settings:
        """The settings as they are now."""
        return self._settings                                                # read by the table, the terminal, the launches

    def palette(self) -> Palette:
        """The current palette, derived; its `kind` decides the `-ansi` theme of the next launch."""
        if self._palette is None:                                            # before `load`
            self._palette = self._read_palette(self._settings.palette)       # the setting's palette
        return self._palette                                                 # derived, limits applied

    def themes(self) -> list[dict[str, object]]:
        """The palettes on offer: the built-in ones and `store.list_themes()`, each with its name, kind and
        swatches (the `themes` command).

        Each entry: `name`, `kind`, `builtin`, `note`, `ground`, `swatches` (purple, blue, green, yellow, orange,
        red, after the limits), `failed` (the roles that took the text colour) and `problem` (a file of `themes/`
        that is no palette, said and drawn without swatches)."""
        imported = sorted(self._store.list_themes(), key=lambda name: (name.casefold(), name))  # as a person reads
        return [self._theme(name, True) for name in BUILTIN] + [self._theme(name, False) for name in imported]

    async def profiles(self) -> list[dict[str, object]] | None:
        """The terminal's colour profiles (`profiles.dump_raw()` through `model.palette_import.parse_profiles`),
        each with whether it can be imported and why not (the `profiles` command).

        None (not a list) when `dconf` is missing or stores no profile, as the adapter answers; a failing `dconf`
        raises `ProfilesError`, never an empty list (hence the annotation)."""
        raw = await self._profiles.dump_raw()                                # `dconf dump`, read-only
        if raw is None:                                                      # no dconf, or nothing stored
            return None                                                      # the panel says there are none
        return [{"id": p.id, "name": p.name, "importable": p.importable, "reason": p.reason}  # as listed
                for p in parse_profiles(raw)]                                # in the `list` key's order

    async def fonts(self) -> dict[str, object]:
        """The `fonts` command's answer: `families`, `fonts.monospace_families()` with the terminal's own family
        first (None when the machine cannot list them), `terminal`, that family, or None when the start read
        none (the page says «the terminal's own first» only then), and `system`, the family drawn in place of one that
        is not installed, or None where the machine does not say it."""
        families = await self._fonts.monospace_families()                    # a failing fc-list raises, raw kept
        own = self._terminal_family                                          # read at start, or None
        if families is not None and own is not None:                         # a list, and the terminal's family
            families = [own, *(f for f in families if f != own)]             # first, once
        return {"families": families, "terminal": own,                       # the list, and which is the terminal's
                "system": await self._fonts.system_monospace()}              # what stands in for one that is not there

    async def load_terminal_font(self) -> None:
        """At start, right after `load` (the launcher awaits it before the first poll, so that no page draws one
        font and then another): the family and size of GNOME Terminal's default
        profile (`model.terminal_font`, from the dump `profiles` reads), kept for `fonts`. On a first start (no
        `font` in the kept file; no `size`: its size too) they are the settings in use, pushed, never written. No
        `dconf`, an unreadable dump, a profile that uses the system's font or none in the dump: today's default,
        said once in the log (`settings.terminal_font`). So it is on a system with no such terminal, the reason said and
        no error: there is nothing to read there."""
        if self._profiles.absent:                                            # it never has one
            return self._log.event("settings.terminal_font", reason=self._profiles.absent)  # said once
        try:
            raw = await self._profiles.dump_raw()                            # `dconf dump`, read-only
            if raw is None:                                                  # no dconf, or nothing stored
                raise NoTerminalFont("no dconf, or no terminal profile stored")
            font = terminal_font(raw)                                        # the default profile's own font
        except (ProfilesError, NoTerminalFont) as error:                     # none to take
            self._log.event("settings.terminal_font", error=str(error))      # said once; the default stays
            return
        self._terminal_family = font.family                                  # first in `fonts`
        first = {k: v for k, v in (("font", font.family), ("size", font.px)) if k in self._unstored}  # a first start's
        if not first:                                                        # the person's own font is kept
            return                                                           # nothing to change
        try:
            self._settings = validate({**asdict(self._settings), **first})   # checked as any value
        except SettingError as error:                                        # a family the setting refuses
            self._log.event("settings.terminal_font", error=str(error))      # said once; the default stays
            return
        self._push()                                                         # before any page draws

    def set_palette(self, name: str) -> None:
        """Apply a palette at once: read (`store.read_theme` or a built-in), `from_file`, `derive`,
        `apply_limits`, save the setting, push `model.state.settings_state`.

        A name that names no palette, or a file that is not a palette (a colour missing, named), raises
        `SettingError` on `palette` with the reason; nothing changes."""
        try:
            palette = self._read_palette(name)                               # built in, or of themes/
        except (StoreError, PaletteError) as error:                          # none such, or not a palette
            raise SettingError("palette", str(error)) from error             # the model's refusal, with the reason
        self._keep(self._changed("palette", name), palette)                  # kept, then pushed

    def set_font(self, family: str) -> None:
        """Set the font of the page and of the terminal widget, save, push."""
        self._keep(self._changed("font", family), self.palette())            # any name the machine may have

    def set_size(self, px: int) -> None:
        """Set the font size within `FONT_SIZE_MIN`..`FONT_SIZE_MAX` (`model.settings.validate`), save, push."""
        self._keep(self._changed("size", px), self.palette())                # 9 to 24

    def set_zoom(self, percent: int) -> None:
        """Set the zoom, `ZOOM_MIN`..`ZOOM_MAX` percent (`model.settings.validate`), save, push: the page takes it as
        `--zoom` and the terminal's font as `drawn_px`."""
        self._keep(self._changed("zoom", percent), self.palette())           # 50 to 200

    def zoom_by(self, direction: int) -> None:
        """One step of the zoom up (`direction` positive) or down, held in the range (`model.settings.zoom_step`),
        saved and pushed as `set_zoom`."""
        self.set_zoom(zoom_step(self._settings.zoom, direction))             # the next multiple of the step

    def set_corners(self, value: str) -> None:
        """Set `corners` to `square` or `round`, save, push; the page gets it only as the `--radius` variable of
        `model.palette.style_vars`."""
        self._keep(self._changed("corners", value), self.palette())          # one of CORNERS

    def set_style(self, value: str) -> None:
        """Set `style` to `retro` or `minimal` (every sign of the window in cells, or as thin lines), save, push; checked
        by `model.settings.validate` as `corners` is (`SettingError` naming it)."""
        self._keep(self._changed("style", value), self.palette())            # one of STYLES

    def set_edge_peek(self, value: str) -> None:
        """Set `edge_peek` to `on` or `off` (a hidden region shown while the pointer rests at its edge of
        the window), save, push; checked by `model.settings.validate` as `corners` is (`SettingError` naming it)."""
        self._keep(self._changed("edge_peek", value), self.palette())        # one of EDGE_PEEK

    def set_file_view(self, kind: str, value: str | None) -> None:
        """Set how the file pane shows the files of `kind` (a kind of `model.file_views`, whose name the setting has):
        `formatted` or `text`, or with None the other one; save, push; checked by `model.settings.validate` as `corners`
        is (`SettingError` naming it)."""
        other = next(v for v in VIEWS if v != getattr(self._settings, kind))  # what a press of the switch asks for
        self._keep(self._changed(kind, value or other), self.palette())      # one of VIEWS

    def set_markdown(self, value: str | None) -> None:
        """`set_file_view` for a Markdown file: the command `markdown`, which came before the other kinds."""
        self.set_file_view("markdown", value)                                # the same act

    def keep_last_choice(self, model: str | None, effort: str | None) -> None:
        """Keep the model and the effort of a person's start that worked (`Lifecycle.start_for_person`
        is its one caller), None for one that ran on Claude Code's own default (auto: the word itself is never kept),
        save, push; each checked by `model.settings.validate` (`SettingError` naming the field).
        The same choice again writes nothing. Not written while the start's settings or palette could not be used (a
        whole write would put the defaults over the person's file), nor when the save fails: the start worked, so a
        failure here is logged (`settings.last_choice`) and never raised."""
        settings = validate({**asdict(self._settings), "last_model": model, "last_effort": effort})  # checked first
        if settings == self._settings or {"settings", "palette"} & self._problems.keys():  # nothing new; or a problem
            return                                                           # the file stays as it is
        try:
            self._keep(settings, self.palette())                             # whole, then pushed
        except StoreError as error:                                          # the disk refused it
            self._log.event("settings.last_choice", error=str(error))        # said in the log; the start stands

    async def import_palette(self, source: str, value: str) -> str:
        """Import a palette (`usecases.imported_palettes`) and return its name; it is listed, not applied."""
        return await self._imports.bring(source, value)

    def set_person_only(self, name: str, value: object) -> None:
        """Change one of `model.settings.PERSON_ONLY` (the cap, the quiet period, the switch's duration,
        `notify`, `quick_commands`, `updates`, `sound`, `start`, `sessions`, and by its earlier names `cli_icon`,
        `by_cli`). The table has already refused this command to an outside caller.

        Text is read as the setting's type (`""` for the cap is no cap); any other setting's name raises
        `SettingError` naming it."""
        if name not in PERSON_ONLY:                                          # not one of the nine
            raise SettingError(name, "not a setting only a person changes")  # refused, named
        name, value = named_now(name, _from_text(name, value), self._settings, self._flat)  # by its name of today
        changed = self._changed(name, value)                                 # checked
        if name == "control" and value == ANY:
            return self._raise(changed)
        self._keep(changed, self.palette())                                  # kept, pushed

    def _raise(self, changed: Settings) -> None:
        """Any session may lead from now on, by the person's press: its mark first, for the file alone does not count; it
        goes again when the settings cannot be saved."""
        try:
            if self._mark is not None:
                self._mark.keep_press(True)
        except OSError as error:
            raise StoreError(f"the change is not saved: {error}") from error
        try:
            self._keep(changed, self.palette())
        except BaseException:
            self._not_raised(self._settings)                                 # as it was before the press
            raise

    def _not_raised(self, settings: Settings) -> Settings:
        """`settings` as they count: `any` without the person's press is no more than one that they pick, and that is
        said. With any other value the mark goes, so that a later line in the file finds none."""
        try:
            there = self._mark is None or self._mark.pressed()
            if settings.control != ANY:
                if self._mark is not None and there:
                    self._mark.keep_press(False)
                return settings
        except OSError as error:                                             # unreadable, or it stays
            self._log.event("settings.mark", error=str(error))
            there = False
        if there or settings.control != ANY:
            return settings
        self._said(ANY, RAISED, None)                                        # until the next change
        return replace(settings, control=PICKED)

    def _changed(self, name: str, value: object) -> Settings:
        """The settings with one value changed, checked whole by `model.settings.validate` (`SettingError`)."""
        return validate({**asdict(self._settings), name: value})             # the model decides

    def _keep(self, settings: Settings, palette: Palette) -> None:
        """Save the settings whole, with what a person wrote in the file meanwhile, then make them current and push: a
        save that fails changes nothing, but for a `control` that allows less (`_lowered`). The file written whole ends
        the problems `load` had with it and with its palette (the key map's stay). While the settings file's own problem
        stands, the file as found is set aside first (`_set_aside`)."""
        self._problems.pop(ANY, None)                                        # said once more if it is still so
        asked = settings.control                                             # by this change, or as it was
        try:
            if "settings" in self._problems:                                 # the start refused the file itself
                self._set_aside()                                            # kept beside it, or nothing written
            else:
                settings, palette = self._by_hand(settings, palette)
            settings = self._not_raised(settings)
            self._store.save_settings(to_keep(settings))                     # `settings.json`, whole
        except StoreError:
            self._lowered(asked)
            raise                                                            # and that it is not kept is said
        self._settings, self._palette, self._in_file = settings, palette, settings  # current
        for part in ("settings", "palette"):                                 # what the new file settles
            self._problems.pop(part, None)                                   # no longer true
        self._push()                                                         # to every page

    def _lowered(self, control: str) -> None:
        """The disk refused a change to `control`. When that lets sessions do less than now, it is so from now on
        whatever the disk says: else the session that has just been told to stop would lead again a moment later.
        The next change that is saved writes it."""
        if CONTROL.index(control) < CONTROL.index(self._settings.control):   # nobody, a picked one, any
            self._settings = replace(self._settings, control=control)
            self._push()

    def _by_hand(self, settings: Settings, palette: Palette) -> tuple[Settings, Palette]:
        """What a person wrote in `settings.json` while the app ran counts from here on, as it would from the next start
        on. A file with something in it that cannot be used is set aside whole, and that is said."""
        try:
            found = self._store.load_settings()                              # as it is now
            both = with_by_hand(found, self._in_file, self._settings, settings) if found else settings  # gone: written
            return both, palette if both.palette == settings.palette else self._read_palette(both.palette)
        except (StoreError, SettingError, PaletteError) as error:            # damaged, or a line of it is refused
            kept = f"settings.json was changed by hand and cannot be used so ({error}). It is kept as {self._set_aside()}"
            self._problems["by hand"] = Problem(kind=_PROBLEM_KIND, message=kept, raw=str(error))
            return settings, palette                                         # the change alone

    def _set_aside(self) -> str | None:
        """The refused `settings.json` copied beside it as found (`store.set_aside_settings`), its name logged
        (`settings.aside`) and given. A copy the store refuses refuses the change, in words that name the file: the
        person's values are never lost to save a change."""
        try:
            name = self._store.set_aside_settings()                          # None: no file to keep
        except StoreError as error:                                          # unreadable, or the folder refuses
            raise StoreError(f"the change is not saved: settings.json could not be kept aside first: {error}") \
                from error                                                   # nothing written
        if name is not None:                                                 # a copy was made
            self._log.event("settings.aside", name=name)                     # where the file was kept
        return name

    def _push(self) -> None:
        """Put the settings as the page takes them: values, variables, the widget's theme, kind, failed roles."""
        if self._settings.sessions != HEADED:                                # one list, however it looks
            self._flat = self._settings.sessions                             # what «one list» comes back to
        self._hub.put("settings", settings_state(self._settings, self.palette(), list(self._problems.values()),
                                                 self.folder_dialog,         # the folder dialog found at start
                                                 self._can.models, self._can.efforts))  # a start's two lists

    def _read_palette(self, name: str) -> Palette:
        """A palette by name, derived and with its limits applied: a built-in one, else `themes/<name>.json`.
        Raises `StoreError` (no such file) or `PaletteError` (a colour missing or malformed, named)."""
        data = BUILTIN[name] if name in BUILTIN else self._store.read_theme(name)  # a file in either case
        return apply_limits(from_file(data))                                 # derived, limits applied

    def _theme(self, name: str, builtin: bool) -> dict[str, object]:
        """One entry of `themes`: the palette read, derived and limited; a file that is no palette carries its
        problem instead of swatches."""
        entry: dict[str, object] = {"name": name, "kind": None, "builtin": builtin, "note": _NOTES.get(name, "")
                                    if builtin else "imported", "ground": None, "swatches": [], "failed": [],
                                    "problem": None}                         # what the panel draws
        try:
            if not builtin and name in BUILTIN:                              # a file named like a built-in palette
                raise PaletteError("name", "a built-in palette has this name: this file cannot be chosen")
            palette = apply_limits(from_file(BUILTIN[name] if builtin else self._store.read_theme(name)))
        except (StoreError, PaletteError) as error:                          # unreadable, or a colour missing
            entry["problem"] = Problem(kind=_PROBLEM_KIND, message=str(error), raw=None)  # said, not drawn
            return entry                                                     # listed all the same
        entry.update(kind=palette.kind, ground=palette.ground, failed=list(palette.failed),  # as derived
                     swatches=[palette.roles[role] for role in _SWATCHES])   # the six roles, limits applied
        return entry                                                         # for the panel

    def tell(self, part: str, message: str | None) -> None:
        """Another file of the app that cannot be used (`part`), said where those of the settings are: once in the message
        line of each page, and at the top of the settings for as long as it is told; None: it is well again. Logged by
        who read it."""
        problem = None if message is None else Problem(kind=_PROBLEM_KIND, message=message, raw=None)  # one a part
        if self._problems.get(part) == problem:                              # said already, or nothing to take back
            return
        self._problems.pop(part, None)
        if problem is not None:
            self._problems[part] = problem                                   # the newest last
        self._push()                                                         # to every page

    def _said(self, setting: str, message: str, raw: str | None, then: str = "") -> None:
        """Keep and log one problem of `load`: the defaults apply to that part, and that is said; `then`, what a
        change will do about it, is added to the words the page shows, never to the log's."""
        self._problems[setting] = Problem(kind=_PROBLEM_KIND, message=message + then, raw=raw)  # kept, one per part
        self._log.event("settings.problem", setting=setting, error=message)  # said

    def _kept_settings(self) -> Settings:
        """`settings.json` checked, a value that is refused left at its default and named; all of them when the file is
        missing or damaged."""
        try:
            data = self._store.load_settings()                               # `{}` when there is none
        except StoreError as error:                                          # damaged
            self._said("settings", f"settings.json cannot be read, the default settings apply: {error}", str(error),
                       _ASIDE_WORDS)                                         # and what a change will do
            return DEFAULTS                                                  # the defaults, said
        good, out = dict(data), {}                                           # what is used; what is not, and why
        while True:                                                          # one line less each time
            try:
                kept = stored(good)                                          # every value within its limits
                break
            except SettingError as error:                                    # a refused value, or an unknown key
                out[error.name] = str(error)                                 # named
                del good[error.name]                                         # it is one of the file's own keys
        if out:                                                              # the file as read; what a change does to it
            self._said("settings", f"settings.json: {_left_out(out, 'setting')}",
                       json.dumps(data, ensure_ascii=False, default=str), _ASIDE_WORDS)
        self._unstored = frozenset({"font", "size"} - set(good))             # a first start's
        self._in_file = kept                                                 # what a later look at it is held against
        return kept                                                          # the person's own, but for those

    def _kept_palette(self) -> Palette:
        """The kept setting's palette; the default palette when it cannot be read (the setting follows it)."""
        try:
            return self._read_palette(self._settings.palette)                # built in, or imported
        except (StoreError, PaletteError) as error:                          # gone, or not a palette any more
            self._said("palette", f"the palette «{self._settings.palette}» cannot be used, the default palette "
                       f"applies: {error}", str(error))                      # said with the reason
            self._settings = replace(self._settings, palette=DEFAULTS.palette)  # the panel shows what applies
            return self._read_palette(DEFAULTS.palette)                      # built in: always readable

    def _kept_keys(self) -> dict[str, str]:
        """`keys.json` checked against the table's names and the system's own chords, a line that cannot be used left out
        and named; the default map there when it is missing, damaged or cannot be used at all."""
        plain = default_keys(self._hub.host)                                 # a first start's
        try:
            data = self._store.load_keys()                                   # None when there is none
        except StoreError as error:                                          # damaged
            self._said("keys", f"keys.json cannot be read, the default key map applies: {error}", str(error))
            return plain                                                     # the default map, said
        if data is None:                                                     # never written
            return plain                                                     # a first start
        try:
            keys, out = kept_keys(data, _command_names(), self._hub.host)    # every value a command or a page action
        except KeymapError as error:                                         # no way back to the list, say
            self._said("keys", f"keys.json is refused, the default key map applies: {error}",
                       json.dumps(data, ensure_ascii=False, default=str))    # the map as read
            return plain                                                     # nothing of it can be used
        if out:                                                              # an action of another version, a bad chord
            self._said("keys", f"keys.json: {_left_out(out, 'key')}", json.dumps(data, ensure_ascii=False, default=str))
        return keys                                                          # the person's own, but for those
