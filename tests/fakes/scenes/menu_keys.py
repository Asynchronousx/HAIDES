"""The scene `menu_keys`: a stored `keys.json` that is the default key map with the pin on `x` and nothing on the history.
A stored map replaces the default one whole (`usecases/settings`)."""
from pathlib import Path                                                     # the app's folder

from ade.model.keymap import DEFAULT_KEYS                                    # the default map, as a first start has it


def prepare(adapters, root: Path) -> None:
    """`keys.json` holds every default chord but those two, and `x` for the pin."""
    left = {chord: value for chord, value in DEFAULT_KEYS.items() if value not in ("pin", "page:history")}
    adapters.store.keys = {**left, "x": "pin"}                               # changed; none
