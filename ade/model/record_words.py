"""What the window says once of a record of sessions, or of the groups of the list, that a start found damaged: what was taken in its place, and where
the damaged file is. Pure. A person who had sessions in the list is never shown an empty one without a word.
"""
from __future__ import annotations


def reason(error: Exception) -> str:
    """Why the system refused a file, in its own words, without the file's name."""
    return getattr(error, "strerror", None) or str(error)


def damaged(label: str, set_aside: str, whole: bool) -> str:
    """The record of the CLI or account called `label` could not be read. `set_aside`: the file's new name, a colon and
    why; `whole`: its last whole copy took its place, else the list begins empty."""
    name = set_aside.partition(": ")[0]                                      # `record.json.unreadable-<stamp>`
    if whole:                                                                # nothing of the list is missing
        return (f"The list of {label}'s sessions was damaged and is back as it was last written. "
                f"The damaged file is kept as {name}.")
    return (f"The list of {label}'s sessions was damaged and begins empty: there was no whole copy of it. The sessions "
            f"are not lost: New session lists those that can be taken up again. The damaged file is kept as {name}.")


def not_kept(label: str, why: str) -> str:
    """The same record, where the system refused even to put it aside: nothing is written over it (`why`: its words)."""
    return (f"The list of {label}'s sessions cannot be read, nor put aside ({why}): it begins empty, and what changes in "
            "it now is not kept.")


def unkept(why: str) -> str:
    """What the person changes in the list (a name, a pin, a group, what is hidden) cannot be written now: a full disk, a
    folder that takes no file (`why`: the system's words)."""
    return (f"What you change in the list cannot be saved now ({why}). It stays as long as HAIDES runs, and is saved as "
            "soon as it can be.")


def groups_damaged(set_aside: str, lost: int, left: int) -> str:
    """The file of the list's groups had `lost` that could not be read, `left` that could; `lost` 0: nothing of it reads.
    `set_aside`: the file's new name, a colon and why."""
    kept = f"The file as it was is kept as {set_aside.partition(': ')[0]}."  # `groups.json.unreadable-<stamp>`
    if not lost:                                                             # no group is left
        return f"The groups of the list could not be read: every session is there, in no group. {kept}"
    first = f"{'One group' if lost == 1 else f'{lost} groups'} of the list could not be read"  # what is gone
    others = "" if not left else ", the other one is as you left it" if left == 1 else \
        f", the other {left} are as you left them"                           # what is not
    return f"{first}{others}: {'its' if lost == 1 else 'their'} sessions are there, in no group. {kept}"


def groups_not_kept(why: str) -> str:
    """The same file, where the system refused even to put it aside: nothing is written over it (`why`: its words)."""
    return (f"The groups of the list cannot be read, nor their file put aside ({why}): every session is there, in no "
            "group, and a group made now is not kept.")
