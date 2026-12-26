"""The place of Claude Code's agent view in the session list: the folder it last opened in, with the model and the
effort it was given, so that the list keeps the view's row from its first opening until the person ends it (the
program's own end, or `agent-view-close`), across restarts. Pure: kept in the layout by `model.view.to_layout` (never
in `record.json`, which refuses unknown fields); read back by `from_saved`, which takes anything else as no place.
"""
from __future__ import annotations

from dataclasses import InitVar, dataclass                                   # the place; what only its check reads
from typing import Mapping                                                   # the stored shape

from ade.model.path_form import LINUX, is_absolute                           # an absolute path, as text
from ade.model.settings import EFFORTS, MODELS                               # the `agent-view` command's own choices

_SAVED_KEYS = frozenset({"folder", "model", "effort"})                       # the stored shape, exactly


@dataclass(frozen=True)
class AgentsPlace:
    """Where the view's row opens the view again: `folder` an absolute path as text (as the opening resolved it),
    `model` and `effort` one of the `agent-view` command's choices, or None (no flag). Anything else: `ValueError`.
    `host`, whose paths these are, is read by the check alone and kept nowhere."""
    folder: str                                                              # absolute, resolved
    model: str | None = None                                                 # `MODELS`, or None
    effort: str | None = None                                                # `EFFORTS`, or None
    host: InitVar[str] = LINUX                                               # the system the check reads the folder for

    def __post_init__(self, host: str) -> None:
        """Refuse what the `agent-view` command refuses, in words."""
        if not isinstance(self.folder, str) or not is_absolute(self.folder, host):  # text, absolute
            raise ValueError(f"the agent view's folder must be an absolute path, not {self.folder!r}")
        if self.model is not None and self.model not in MODELS:              # one of the four, or none
            raise ValueError(f"the agent view's model must be one of {', '.join(MODELS)}, not {self.model!r}")
        if self.effort is not None and self.effort not in EFFORTS:           # one of the five, or none
            raise ValueError(f"the agent view's effort must be one of {', '.join(EFFORTS)}, not {self.effort!r}")


def to_saved(place: AgentsPlace) -> dict[str, object]:
    """The place as plain JSON for the layout file: its three fields, nothing derived."""
    return {"folder": place.folder, "model": place.model, "effort": place.effort}  # the stored shape


def from_saved(data: object, host: str = LINUX) -> AgentsPlace | None:
    """The place a layout file holds, or None for anything that is not exactly the stored shape (another type, a key
    missing or added, a value of another type, a folder not absolute, a model or an effort the command does not
    offer): a file written before the place existed, or by hand, reads as no place, never as an error. `host`: whose
    paths the file holds."""
    if not isinstance(data, Mapping) or set(data) != _SAVED_KEYS:            # not the shape
        return None                                                          # no place
    values = (data["folder"], data["model"], data["effort"])                 # as stored
    if not all(v is None or isinstance(v, str) for v in values):             # a number, a list, an object
        return None                                                          # no place
    try:
        return AgentsPlace(*values, host)                                    # checked as the command checks it
    except ValueError:                                                       # a relative folder, an unknown choice
        return None                                                          # no place
