"""The scene `terminal_font` (`--scene terminal_font`): GNOME Terminal's default profile
names its own font, `Monospace 12` (GNOME's own default description), not the system's; the families listed are the
fake lister's. On a first start (the fake app keeps no settings file) the page then draws `Monospace` at 16 px. The
shared fixture `tests/fixtures/terminal-profiles.dconf` is not used here and not changed. Made-up id.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

PROFILE = "00000000-0000-4000-8000-0000000000cc"                             # a made-up profile id
DUMP = (f"[/]\nlist=['{PROFILE}']\ndefault='{PROFILE}'\n\n"
        f"[:{PROFILE}]\nfont='Monospace 12'\nuse-system-font=false\nvisible-name='Made-up'\n")  # as `dconf dump` prints


def prepare(adapters, root: Path) -> None:
    """The profiles' dump the start reads."""
    adapters.profiles.raw = DUMP                                             # what `dconf dump` would print
    adapters.fonts.system = "Made-Up Mono"                                   # what `fc-match monospace` would name
