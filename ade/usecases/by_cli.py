"""Whether the session list stands under one heading for each CLI, and which (`model/by_cli` has the rules): the setting
`by_cli`, the accounts that the row of signs leaves out, the folds and the headings' order of the view, read from the
pushed state at each order of the rows. `usecases/groups` holds one: its groups stand under them. No state of its own."""
from __future__ import annotations

from dataclasses import replace                                              # the view with other folds
from typing import Callable, Sequence                                        # who there is; read-only

from ade.model.by_cli import Heading, folds, heads_state, headings, moved    # the rules
from ade.model.groups import Group, GroupState                               # a group; what the page receives
from ade.model.session import Row                                            # a session
from ade.model.source import Source                                          # an account
from ade.usecases.view import ViewHub                                        # the settings and the view, as they are


class ByCli:
    """The headings of the list, when it has them."""

    def __init__(self, hub: ViewHub, sources: Callable[[], Sequence[Source]]):
        """The pushed state; every account, in their order."""
        self._hub, self._sources = hub, sources                              # asked at each order

    def wanted(self) -> bool:
        """Whether the person asked for headings (`model.settings.BY_CLI`)."""
        settings = self._hub.state().get("settings") or {}                   # nothing yet before the first push
        return settings.get("values", {}).get("by_cli") == "on"              # off by default

    def headings(self, rows: Sequence[Row]) -> tuple[Heading, ...]:
        """The headings over `rows`; none when they are not asked for, or no session is listed."""
        if not self.wanted():                                                # one's own order
            return ()                                                        # none
        return headings(rows, self._sources(), self._hub.view.hidden_sources, self._hub.view.cli_order)  # the rule

    def state(self, heads: Sequence[Heading], rows: Sequence[Row], groups: Sequence[Group]) -> list[GroupState]:
        """`heads` as the page receives them, folded as the view has them, with the parts of `groups` under each."""
        return heads_state(heads, self._hub.view.folded_clis, rows, groups)  # in the drawn order

    def move(self, heads: Sequence[Heading], id: str, neighbour: str, side: str) -> None:
        """A heading put on `side` of another, both of `heads`: saved with the view, as a fold is."""
        self._hub.apply(lambda v: replace(v, cli_order=moved(v.cli_order, heads, v.hidden_sources, id, neighbour, side)))

    def fold(self, id: str, folded: bool) -> None:
        """A heading folded, or open again: saved with the view, as every change of it."""
        self._hub.apply(lambda v: replace(v, folded_clis=folds(v.folded_clis, id, folded)))  # the rows: the caller's
