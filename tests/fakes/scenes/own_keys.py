"""The scene `own_keys`: a stored `keys.json` that is the default key map plus a key of one's own on acts that cannot
be taken back, the history on `h` as it is. A stored map replaces the default one whole (`usecases/settings`)."""
from pathlib import Path                                                     # the app's folder

from ade.model.keymap import DEFAULT_KEYS                                    # the default map, as a first start has it

OWN = {"x": "forget-all", "y": "hide-all", "z": "account-logout", "v": "agent-view-close", "k": "delete"}


def prepare(adapters, root: Path) -> None:
    """`keys.json` holds every default chord whose key is not needed, and those of one's own."""
    adapters.store.keys = {**DEFAULT_KEYS, **OWN}                            # what a person writes by hand
