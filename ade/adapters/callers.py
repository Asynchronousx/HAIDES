"""Which session a call comes from: the variables that coding CLIs set for the commands of their sessions, as they stand
in this process's environment. Whoever finds one is called by a session, never by the person's own hand.

Claude Code's own, the first mark of every CLI that a file describes (`model/cli_description`) or, without it, another
that bears its name, and the names that several others share. Only what a CLI says of itself: a program that wants to pass for the person takes them out.
"""
from __future__ import annotations

from typing import Mapping                                                   # an environment

from ade.adapters.descriptions import Descriptions                           # the CLIs that files describe
from ade.adapters.env import CALLER_VARIABLE, Env                            # Claude Code's; the environment
from ade.model.control import OTHERS, SHARED                                 # set by CLIs that HAIDES may not know

LONGEST = 200                                                                # characters of a value: an id is short


def session_variables(env: Env) -> dict[str, str]:
    """Each such variable that is set, with its value; empty in a terminal of the person's own."""
    own = {CALLER_VARIABLE: env.caller_session_id()}                         # Claude Code's
    around = env.environment()                                               # a copy
    marks = [name for one in Descriptions(env).now().good for name in _of(one.marks, around)]
    return {name: value[:LONGEST] for name, value in {**{name: around.get(name) for name in (*marks, *SHARED, *OTHERS)},
                                                      **own}.items() if value}  # an empty one names none


def _of(marks: tuple[str, ...], around: Mapping[str, str]) -> tuple[str, ...]:
    """What tells of a session of the CLI that sets `marks`: the first, which holds its id; without it any other that
    bears the CLI's own name, and not one that every program knows, as a pager's."""
    if not marks or around.get(marks[0]):
        return marks[:1]
    return tuple(name for name in marks if name.split("_")[0] == marks[0].split("_")[0])
