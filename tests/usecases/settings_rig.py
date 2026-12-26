"""The settings service over the fakes: one `SettingsService` with an in-memory store, a font
lister, the terminal profiles' fixture, a hub and a log in memory. `DamagedStore` stands for a store whose files
exist and cannot be read (the real store raises `StoreError` naming the file). Made-up names and colours only.
"""
from __future__ import annotations

from ade.adapters.claude.source import CAN                                   # what the default source offers
from ade.adapters.settings_store import StoreError                           # what a damaged file raises
from ade.usecases.settings import SettingsService                            # under test
from ade.usecases.view import ViewHub                                        # where the settings are pushed
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.font_lister import FakeFontLister                           # made-up families
from tests.fakes.log import FakeLog                                          # events in memory
from tests.fakes.settings_store import FakeSettingsStore                     # files in memory
from tests.fakes.terminal_profiles import FakeTerminalProfiles               # the fixture's dump

MADE_UP = {                                                                  # a palette file of made-up colours
    "name": "made-up night", "kind": "dark", "ground": "#101418", "text": "#e4e8ec", "cursor": "#f0c060",
    "black": "#1c2026", "red": "#d06050", "green": "#60b060", "yellow": "#c8b050", "blue": "#5090d0",
    "magenta": "#b070d0", "cyan": "#40b0b0", "white": "#c0c4c8", "bright_black": "#606870",
    "bright_red": "#f07868", "bright_green": "#80d080", "bright_yellow": "#e8d070", "bright_blue": "#70b0f0",
    "bright_magenta": "#d090f0", "bright_cyan": "#60d0d0", "bright_white": "#f4f6f8",
}


class DamagedStore(FakeSettingsStore):
    """A store whose settings or key map file exists and is not JSON, as the real one raises it."""

    def __init__(self, settings: bool = False, keys: bool = False):
        """`settings`, `keys`: which file is damaged."""
        super().__init__()                                                   # everything else in memory
        self.damaged_settings, self.damaged_keys = settings, keys            # which file fails

    def load_settings(self) -> dict[str, object]:
        """Raises like the real store on a damaged `settings.json`."""
        if self.damaged_settings:                                            # the damaged file
            raise StoreError("/made-up/config/ade/settings.json: not JSON: Expecting value: line 1 column 1 (char 0)")
        return super().load_settings()                                       # as stored

    def load_keys(self) -> dict[str, object] | None:
        """Raises like the real store on a damaged `keys.json`."""
        if self.damaged_keys:                                                # the damaged file
            raise StoreError("/made-up/config/ade/keys.json: not a JSON object")
        return super().load_keys()                                           # as stored

    def set_aside_settings(self) -> str | None:
        """A damaged `settings.json` is kept aside as the real store copies one (its made-up text recorded in
        `asides`); otherwise as the fake does it."""
        if self.damaged_settings:                                            # the damaged file is there
            return self._aside("{made-up damaged text")                      # recorded, named
        return super().set_aside_settings()                                  # as stored


class Settled:
    """The service and its fakes, by name."""

    def __init__(self, store: FakeSettingsStore | None = None):
        """Build the service over fresh fakes (or the store given); nothing is loaded."""
        self.store = store or FakeSettingsStore()                            # files in memory
        self.fonts, self.profiles, self.log = FakeFontLister(), FakeTerminalProfiles(), FakeLog()  # the other fakes
        self.hub = ViewHub(FakeClock(), self.store, self.log)                # the pushed tree
        self.pushed: list[dict] = []                                         # every tree pushed to a page
        self.hub.subscribe(self.pushed.append)                               # one page
        self.service = SettingsService(self.store, self.fonts, self.profiles, self.hub, self.log, CAN)  # under test

    @property
    def settings(self) -> dict:
        """The `settings` part as last pushed."""
        return self.hub.state()["settings"]                                  # values, vars, ansi, kind, failed

    @property
    def keys(self) -> dict:
        """The `keys` part as last pushed."""
        return self.hub.state()["keys"]                                      # chord → value

    def said(self) -> list[tuple[str, dict]]:
        """The settings' problems logged, as (kind, fields)."""
        return [e for e in self.log.events if e[0] == "settings.problem"]    # in order
