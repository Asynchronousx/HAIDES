"""What narrows the list: the filter's line and the row of the CLIs' signs. Its results are a state part of their own,
`search`, put at every read of any list (`Sessions.on_read`: after every poll) and at every command of the two (`filter`,
`filter-folder`, `filter-working`, `filter-leading`; `filter-clis`, `filter-source`), from the view, the rows the person sees
(`Sessions.shown_rows`, the hidden ones already out) and the records' hidden entries. The rules are `model/search`'s.
The line's text is `model.view.View.filter` (closed: None; open with nothing typed: ""), the folder `View.only_folder` (as
the person reads it: `Sessions.shown`), «Working» `View.only_working`, «Leading» `View.only_leading`: one of these at
a time. The accounts left
out are `View.hidden_sources` (their ids), beside all of that and with the line closed too: the line finds and offers only
what they leave. Nothing is read from disk here: a hidden entry's first prompt is the history's, read when the panel opens.

The folder is let go, the line staying open, when the selection moves to a row outside it (`Sessions.on_moved`, never at a
poll) and when no row is left of it, once every list was read whole (a failed read keeps it) or by a choice of accounts.
An account left out is listed again when the selection moves to a session of its own, and when its sessions are all gone or
it leaves the app: it has no sign to press any more. When nothing else would be listed, every account is: never an empty
list by the signs alone.

«Working» is let go in the same way when no row is left to draw. The selected row, once drawn there, goes on
being drawn while it is selected, at rest or not, and so does a row the selection moves to (`View.kept`): a «ready»
row turns grey at the press that opens it, and must not leave the list under the pointer. A row that was selected at
rest before «Working» was chosen is not drawn: the line said how many are active.

«Leading» is the session that leads the others and those with an order out (`model/led`), as `state.lead` has them; it is
let go with the leading, and the results follow that part at every push (`follow`): an order is over between two reads.
"""
from __future__ import annotations

from dataclasses import replace                                              # a row kept
from typing import Callable, Sequence                                        # a transition; rows

from ade.adapters.clock import Clock                                         # «2h ago»
from ade.adapters.source_port import SessionSource                           # an account that leaves
from ade.model.history_state import (FolderChosen, FolderOffer, SearchState,  # the part's shapes
                                     empty_search, hidden_state)
from ade.model.led import led_keys, leading_rows                             # the one that leads, and its own
from ade.model.record import HISTORY_SHOWN                                   # the history's bound
from ade.model.search import (Folder, count_words, entries_in_folder,  # the rules
                              folder_label, folder_offer, folder_rest, held_by, in_folder, listed_entries,
                              listed_rows, matching_entries, matching_rows, words, working_offer, working_rows)
from ade.model.session import Row                                            # a row
from ade.model.source import full_key, source_of                             # an account's key; whose a row is
from ade.model.state import State                                            # every push
from ade.model.view import View                                              # the shared view
from ade.model.view_filter import (set_cli_row, set_filter, set_hidden_sources, set_only_working,  # its transitions
                                   set_only_folder, set_only_leading)
from ade.usecases import history                                             # the hidden ones
from ade.usecases.sessions import Sessions                                   # the rows
from ade.usecases.view import ViewHub                                        # the view; the part

NONE_WORKING = "filter-working: no session is working, ready or needs you"   # nothing to show
NONE_LEADING = "filter-leading: no session leads the others"                 # the same
NONE_OF_IT = "filter-source: that account has no session in the list"        # the same
ONE_ALONE = "filter-source: every session in the list is on that account"     # nothing to leave out


class Search:
    """No state of its own but the key the selection last moved to and whether the person left out all: the view holds
    the text and the folder, `Sessions` the rows and the records."""

    def __init__(self, hub: ViewHub, sessions: Sessions, clock: Clock):
        """The view and its part, the rows and the records, the wall clock."""
        self._hub, self._sessions, self._clock = hub, sessions, clock        # collaborators
        self._told: str | None = None                                        # the key the selection last moved to
        self._none = False                                                   # the person left out every account
        self._led: tuple[str, ...] = ()                                      # who led, and whom, at the last push

    def apply(self, text: str | None) -> View:
        """`filter [text]`: the view's text set (`model.view_filter.set_filter`: saved, pushed as every view change; None
        lets the folder go too), then the results put."""
        view = self._hub.apply(lambda v: set_filter(v, text))                # the line opened, typed in or closed
        self.refresh()                                                       # its results
        return view                                                          # as applied

    def choose_folder(self, path: str | None) -> View:
        """`filter-folder [folder]`: one folder's rows alone (the line opened if closed), or every folder again (None);
        a folder no row the person sees runs in is refused in words, nothing changed."""
        folder = None if path is None else self._sessions.shown(path)        # as the person reads it
        if folder is not None and not in_folder(self._listed(), folder, self._sessions.shown):
            raise ValueError(f"filter-folder: no session in the list runs in {folder}")  # nothing to show
        view = self._hub.apply(lambda v: set_only_folder(v, folder))         # saved and pushed
        self.refresh()                                                       # its results
        return view                                                          # as applied

    def show_clis(self, on: bool) -> View:
        """`filter-clis on`: the row of the CLIs' signs open, or closed; the accounts left out stay so."""
        return self._hub.apply(lambda v: set_cli_row(v, on))                 # pushed; the list as it was

    def choose_source(self, id: str | None, shown: bool | None = None) -> View:
        """`filter-source [source] [shown]`: an account, by its id, left out of the list (`shown` false), listed again
        (true) or the only one listed (None); with no account, every one listed. All of them may be left out: the page
        says so and lists every one again in one press. An account with no session in the list, and alone the only one
        that has any, are refused in words, nothing changed."""
        held = held_by(self._sessions.shown_rows())                          # those with a session
        if id is not None and id not in held:                                # no sign of it in the row
            raise ValueError(NONE_OF_IT)                                     # nothing to show or to leave out
        if id is not None and shown is None and len(held) == 1:              # the list is its own already
            raise ValueError(ONE_ALONE)                                      # no other to leave out
        hidden = frozenset(self._hub.view.hidden_sources)                    # as it was
        if id is None:                                                       # every account
            hidden = frozenset()                                             # none left out
        elif shown is None:                                                  # this one alone
            hidden = held - {id}                                             # the others left out
        else:                                                                # this one, the others as they were
            hidden = hidden - {id} if shown else hidden | {id}               # listed, or left out
        self._none = held <= hidden                                          # all of them: as chosen, no read undoes it
        self._leave_out(hidden)                                              # the rest as it was
        self._folder_read()                                                  # a folder with none of them left
        self._working_read()                                                 # «Working» the same
        self.refresh()                                                       # its results
        return self._hub.view                                                # as applied

    def choose_working(self, on: bool) -> View:
        """`filter-working on`: «Working» (the line opened if closed), or every session again; refused in words when
        no row is active, nothing changed."""
        drawn = working_rows(self._listed(), self._hub.view.kept)            # what it draws
        return self._choose(on, drawn, set_only_working, NONE_WORKING)

    def choose_leading(self, on: bool) -> View:
        """`filter-leading on`: «Leading» (the line opened if closed), or every session again; refused in words while
        nobody leads, nothing changed."""
        drawn = leading_rows(self._listed(), led_keys(self._hub.state().get("lead")), self._hub.view.kept)
        return self._choose(on, drawn, set_only_leading, NONE_LEADING)

    def _choose(self, on: bool, drawn: Sequence[Row], change: Callable[..., View], none: str) -> View:
        """One of the two shown alone, or let go: `drawn` are the rows it draws, `none` says that there are none."""
        if on and not drawn:                                                 # an empty list
            raise ValueError(none)                                           # nothing to show
        selected = self._hub.view.selected
        kept = selected if any(r.key == selected for r in drawn) else None   # the selected row, when it is drawn
        view = self._hub.apply(lambda v: change(v, on, kept))                # saved and pushed
        self.refresh()                                                       # its results
        return view                                                          # as applied

    def follow(self, state: State) -> None:
        """Every push (`ViewHub.subscribe`): when another session leads, or others have an order out, the results are
        theirs, and «Leading» goes when nobody leads any more."""
        led = led_keys(state.get("lead"))
        if led == self._led:                                                 # nearly always, and what this itself pushes
            return
        self._led = led
        if self._hub.view.only_leading and not led:                          # it ended
            self._hub.apply(lambda v: set_only_leading(v, False))            # every session again, the line open
        if self._hub.view.filter is not None:                                # the line offers it, or finds by its words
            self.refresh()

    def moved(self, row: Row | None) -> None:
        """`Sessions.on_moved`'s listener, the selection moved to ANOTHER row: the account it is of is listed again when it
        was left out; a folder shown alone that it is not in is let go; under «Working» it is drawn while it is
        selected."""
        key = None if row is None else row.key                               # where it went
        told, self._told = self._told, key                                   # kept for the next move
        if key == told:                                                      # the same row, read again
            return                                                           # as it is
        view, outside = self._hub.view, False                                # what narrows the list
        if row is not None and not listed_rows((row,), view.hidden_sources):  # of an account left out
            self._none = False                                               # not every one any more
            self._leave_out(frozenset(view.hidden_sources) - {source_of(row.key)})  # listed again
            outside = True                                                   # its results change
        if row is not None and view.only_folder is not None and not in_place(self._sessions, view, (row,)):
            self._hub.apply(lambda v: set_only_folder(v, None))              # every folder, the line open
            outside = True                                                   # its results change
        if view.only_working or view.only_leading:                           # under one of the two
            self._hub.apply(lambda v: _keeping(v, key))                      # drawn, at rest or not
            self._working_read()                                             # let go when no row is left
        if outside or view.only_working or view.only_leading:                              # something changed
            self.refresh()                                                   # its results; the row it left goes at rest

    async def on_poll(self, row: Row | None) -> None:
        """After every read of any list (`Sessions.on_read`'s listener): the results follow the new rows; an account left
        out whose sessions are gone is no longer one, and a folder or «Working» with no row left is let go, each once
        the lists it depends on were read whole."""
        self._sources_read()                                                 # the accounts left out
        if self._sessions.all_read():                                        # each list whole
            self._folder_read()                                              # the folder
        self._working_read()                                                 # the same for «Working»
        self.refresh()                                                       # whatever is selected

    def left(self, source: SessionSource) -> None:
        """An account left the app (`Sources.on_removed`'s listener): it is no longer left out of the list, and when
        nothing else would be listed every one is; the results follow the rows that are left."""
        self._sources_read()                                                 # its reads went with it
        self.refresh()                                                       # its rows are out already

    def _listed(self) -> tuple[Row, ...]:
        """The rows of the accounts listed, whatever the line shows of them."""
        return listed_rows(self._sessions.shown_rows(), self._hub.view.hidden_sources)  # none hidden

    def _leave_out(self, ids: frozenset[str]) -> None:
        """The accounts left out from now on: saved and pushed when they are others than before, or the row is closed."""
        self._hub.apply(lambda v: set_hidden_sources(v, ids))                # the row open when one more is
        self._ordered()                                                      # one sign left: no headings

    def _ordered(self) -> None:
        """The rows ordered again when the person asked for the CLIs' headings: whether they are in force hangs on which
        accounts are listed (`model.by_cli.headings`)."""
        if self._sessions.groups.by_cli.wanted():                            # else no order depends on it
            self._sessions.order_again()                                     # pushed when it changed

    def _sources_read(self) -> None:
        """The accounts left out against the last reads: one with no session, its own list read whole, is no longer one;
        when no other has a session either, each list of those read whole, every one is listed, unless the person had
        left out every one."""
        hidden = frozenset(self._hub.view.hidden_sources)                    # as chosen
        if not hidden:                                                       # every account is listed
            return                                                           # nothing to look at
        held = held_by(self._sessions.shown_rows())                          # those with a session
        stay = frozenset(id for id in hidden if id in held or self._sessions.unread(full_key(id, "")))  # or unknown
        others = [id for id, _ in self._sessions.records() if id not in stay]  # the accounts listed
        if not self._none and not held - stay and not any(self._sessions.unread(full_key(id, "")) for id in others):
            stay = frozenset()                                               # an empty list nobody asked for: every one
        if stay != hidden:                                                   # not as chosen any more
            self._leave_out(stay)                                            # the rest as it was

    def _folder_read(self) -> None:
        """A folder shown alone with no listed row left in it let go: every folder again, the line open."""
        view = self._hub.view                                                # the folder, if any
        if view.only_folder is not None and not in_place(self._sessions, view, self._listed()):  # none left
            self._hub.apply(lambda v: set_only_folder(v, None))              # saved and pushed

    def _working_read(self) -> None:
        """«Working», or «Leading», against the last reads, when each was whole: with no row left it is let go, the line open; the
        selected row, active now, is noted as kept, so that it stays drawn when it comes to rest."""
        view = self._hub.view                                                # what is selected, what is kept
        if not (view.only_working or view.only_leading) or not self._sessions.all_read():  # not chosen, or a read that failed
            return                                                           # as it is
        led = led_keys(self._hub.state().get("lead"))
        drawn = [r.key for r in shown_alone(self._listed(), view, led)]      # the rows it draws now
        if not drawn:                                                        # none left
            self._hub.apply(lambda v: replace(v, only_working=False, only_leading=False, kept=None))  # every session again
        elif view.selected in drawn and view.kept != view.selected:          # selected, active, not noted yet
            self._hub.apply(lambda v: _keeping(v, v.selected))               # kept from now on

    def refresh(self) -> None:
        """Put `search`: nothing while nothing narrows the list; else the drawn rows, the head's `n of m` and, while the
        line is open, the hidden entries that match (the history's bound; none under «Working»: a hidden session is
        not active), the folders and «Working» offered (nothing typed, nothing shown alone), «Leading» while somebody
        leads, the folders
        beyond the first ones, and the folder chosen."""
        view = self._hub.view                                                # the text, what is shown alone
        if view.filter is None and not view.hidden_sources:                  # nothing narrows it
            self._hub.put("search", empty_search())                          # pushed only when it changed
            return                                                           # done
        rows, shown, folder = self._listed(), self._sessions.shown, view.only_folder  # the accounts listed
        led = led_keys(self._hub.state().get("lead"))                         # the one that leads, and its own
        drawn, every = drawn_rows(self._sessions, view, led), len(self._sessions.shown_rows())  # the rows drawn; of how many
        alone = view.only_working or view.only_leading                       # no hidden session is either
        none = alone or view.filter is None                                  # no history under the list
        entries = () if none else listed_entries(history.hidden(self._sessions), view.hidden_sources)  # each account's
        entries = entries if folder is None else entries_in_folder(entries, folder, shown)  # of the folder only
        said = self._sessions.source_words()                                 # what finds an account's own
        hidden = matching_entries(entries, view.filter, said)[:HISTORY_SHOWN]  # the history's
        offering = view.filter is not None and folder is None and not alone and not words(view.filter)
        offer, more = folder_offer(rows, shown) if offering else ((), 0)  # the first, the number beyond
        rest = folder_rest(rows, shown) if offering else ()            # those beyond, drawn unfolded
        chosen = None if folder is None else FolderChosen(                   # as the line draws it
            path=next((r.cwd for r in in_folder(rows, folder, shown)), folder), label=folder_label(rows, folder, shown))
        now = self._clock.now()                                              # «2h ago»
        self._hub.put("search", SearchState(text=view.filter, keys=[r.key for r in drawn],
                                            hidden=[hidden_state(e, now) for e in hidden],
                                            count=count_words(len(drawn), every),  # `n of m`
                                            folders=[offered(f) for f in offer], folders_more=more, folder=chosen,
                                            folders_rest=[offered(f) for f in rest],
                                            working=working_offer(rows) if offering else 0,
                                            leading=len(leading_rows(rows, led)) if offering else 0))  # pushed


def offered(folder: Folder) -> FolderOffer:
    """A folder of the offer, as pushed: its path, its label, its rows."""
    return FolderOffer(path=folder.path, label=folder.label, sessions=folder.sessions)  # the pushed shape


def in_place(sessions: Sessions, view: View, rows: Sequence[Row]) -> tuple[Row, ...]:
    """Those of `rows` that stand in the folder the filter shows alone; all of them with none."""
    return tuple(rows) if view.only_folder is None else in_folder(rows, view.only_folder, sessions.shown)  # its rows


def shown_alone(rows: Sequence[Row], view: View, led: Sequence[str]) -> tuple[Row, ...]:
    """Those of `rows` that «Working» or «Leading» draws, with the row kept; all of them with neither."""
    if view.only_working:
        return working_rows(rows, view.kept)
    return leading_rows(rows, led, view.kept) if view.only_leading else tuple(rows)


def _keeping(view: View, key: str | None) -> View:
    """The one shown alone now, going on to draw the row `key`."""
    return replace(view, kept=key)


def drawn_rows(sessions: Sessions, view: View, led: Sequence[str]) -> tuple[Row, ...]:
    """The rows `hide-all` and the keys over the list go over: every row the person sees, but those of the accounts left
    out, and of these the ones the open filter keeps (its folder's, the active ones or `led`; then its words')."""
    rows = in_place(sessions, view, listed_rows(sessions.shown_rows(), view.hidden_sources))  # none hidden
    rows = shown_alone(rows, view, led)                                      # one of the two, or neither
    return rows if view.filter is None else matching_rows(rows, view.filter, sessions.source_words(), led)  # the line's
