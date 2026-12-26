"""Which model a person has set in a described CLI, for a start that names none: how its file says that this is found
(the table `[models.set]`), by a line of the CLI or in the file the CLI keeps its settings in, and what is taken from
there: the model, its provider, how hard it is to think, and nothing else. A CLI whose agents can each have a model of
their own says so in `[models.set.agent]`: the one that a start gets comes before the model of all. Pure;
`usecases/held_set` asks and reads.
"""
from __future__ import annotations

import json                                                                  # an answer; a file of settings
import re                                                                    # what a file may be called
import tomllib                                                               # the other form of such a file
from dataclasses import dataclass                                            # the shape

from ade.model.cli_models_read import ID, NAME_MAX, Model, first, under      # one of them; a way through an answer
from ade.model.cli_table import Table, key_path, line_of, matching           # one table, its values checked
from ade.model.line_fill import filled_in                                    # the folder in its line
from ade.model.terminal.safe_text import one_line                            # a provider's name, made safe

TOML = ".toml"                                                               # else the file is one of JSON
_FILE = re.compile(r"(?!\.+/)[A-Za-z0-9._-]+(?:/(?!\.+/)[A-Za-z0-9._-]+){0,3}(?<=\w)\.(?:json|toml)")  # below a folder


@dataclass(frozen=True)
class OfAgent:
    """The table `[models.set.agent]`: the settings of each agent by its name, and which one a start gets."""
    agents: str                                                              # the key of the table that holds them
    usual: str                                                               # who a start gets while nobody says another
    model: str                                                               # the key of the model, below the agent
    default: str = ""                                                        # the key that names another one
    provider: str = ""                                                       # below the agent too: as in `SetBy`
    effort: str = ""

    def of(self, said: list[object]) -> list[object]:
        """What these settings say of the agent that a start gets, in their order."""
        named = [first(one, self.default) for one in said]                   # the last that names one counts
        who = next((one for one in reversed(named) if one), self.usual)
        return [each[who] for each in under(said, self.agents) if isinstance(each, dict) and who in each]


@dataclass(frozen=True)
class SetBy:
    """The table `[models.set]`: a line, or a file."""
    model: str                                                               # the key of the model
    listed: tuple[str, ...] = ()                                             # the line that prints the settings in JSON
                                                                             # for a session's `{folder}`
    file: str = ""                                                           # or their file, below the account's folder
    here: str = ""                                                           # and one below the session's own folder,
                                                                             # for who trusts it
    provider: str = ""                                                       # the key of its provider: the id is then
                                                                             # `<provider>/<model>`
    effort: str = ""                                                         # the key of how hard it is to think
    agent: OfAgent | None = None                                             # an agent can have a model of its own

    def line(self, folder: str) -> tuple[str, ...]:
        """The line, for a session in `folder`."""
        return filled_in(self.listed, {"folder": folder})

    def read(self, text: str, file: str = "") -> Model | None:
        """The model that the settings name, with the one effort that is set; None when they name none. Of a list of
        settings the last that names one counts, and the agent's own comes before the one of all. `file`: whose content
        the text is. `ValueError`, in words, when it cannot be read at all."""
        try:
            said = tomllib.loads(text) if file.endswith(TOML) else json.loads(text or "{}")  # no file: nothing set
        except (ValueError, RecursionError) as error:
            raise ValueError("its settings are in no form that can be read") from error  # never with their content
        entries = under([said], "")                                          # itself, or each of a list
        own = None if self.agent is None else _last(self.agent, self.agent.of(entries))
        return own or _last(self, entries)


def _last(keys: SetBy | OfAgent, said: list[object]) -> Model | None:
    """The model that the last of these names under `keys`; None when none does."""
    found = None
    for one in said:
        bare, group, effort = (first(one, key) for key in (keys.model, keys.provider, keys.effort))
        id = f"{group}/{bare}" if group else bare
        if ID.fullmatch(id) and not (keys.provider and not group):           # a model without its provider is not known
            found = Model(id, one_line(bare, NAME_MAX), (effort,) if ID.fullmatch(effort) else (),
                          one_line(group, NAME_MAX))
    return found


def set_of(table: Table | None) -> SetBy | None:
    """The table `[models.set]`; None without one."""
    if table is None:                                                        # nobody can say which
        return None
    listed = table.take("list", line_of("folder"), False) or ()
    path = matching(_FILE, "the path of a `.json` or `.toml` file below a folder")
    file, here = ("", "") if listed else (table.take("file", path), table.take("here", path, False) or "")  # one way
    set_by = SetBy(table.take("model", key_path), listed, file, here,
                   *(table.take(key, key_path, False) or "" for key in ("provider", "effort")),
                   agent=_agent_of(table.table("agent", False)))
    table.done()                                                             # nothing else in it
    return set_by


def _agent_of(table: Table | None) -> OfAgent | None:
    """The table `[models.set.agent]`; None without one."""
    if table is None:                                                        # its agents have none of their own
        return None
    agent = OfAgent(table.take("agents", key_path), table.take("usual", matching(ID, "the name of an agent")),
                    table.take("model", key_path),
                    *(table.take(key, key_path, False) or "" for key in ("default", "provider", "effort")))
    table.done()
    return agent

