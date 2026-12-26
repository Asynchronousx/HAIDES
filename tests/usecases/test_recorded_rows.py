"""Lost sessions are rows: what was open when the app stopped comes back in the list at its place,
asleep, after a restart of the app made in-process (two backends over one fake `record.json`: the fake app makes a new
folder at every run). `Sessions.rows()` keeps «listed by Claude Code»; `shown_rows()` adds the drawn rows.
Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.model.session import WORDS_ASLEEP                                   # a recorded row's words
from ade.model.view import select                                            # the selection
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

T = 1794508000000                                                            # a made-up start, milliseconds
A, B, L = "0000000a", "0000000b", "0000000c"                                 # two listed background rows; one lost
I = "00000000-0000-4000-8000-0000000000b1"                                   # the interactive row's conversation
KEY_I, SID_L = f"sid:{I}", "00000000-0000-4000-8000-00000000000c"            # its key; L's conversation
NEEDS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # A needs you
UNREAD = CliError("made-up list failure", CliResult(CommandLine(("claude", "agents"), "/"), 1, "", "made-up"))


def before() -> list:
    """The list while the first start runs: A (needs you), the interactive row, L (not running), B."""
    return [entry(A, startedAt=T + 300, **NEEDS), interactive(startedAt=T + 200),
            entry(L, pid=None, cwd="/home/user/project-9", startedAt=T + 250), entry(B, startedAt=T + 100)]


def after() -> list:
    """The list after the restart: A and B only (the machine stopped: the interactive row and L are gone)."""
    return [entry(A, startedAt=T + 300, **NEEDS), entry(B, startedAt=T + 100)]


async def restarted(tmp_path, first: list, then: list, polls: int = 1) -> Rig:
    """The app run once over `first` (its record written), then started again over the same record with `then`
    listed; the second start's rig after its load and `polls` reads."""
    one = Rig(tmp_path / "1", first)                                         # the first start
    await one.sessions.load_record()                                         # no file yet
    await one.sessions.poll_once()                                           # everything recorded, open
    two = Rig(tmp_path / "2", then)                                          # the app started again
    two.adapters.record.record = one.adapters.record.record                  # the same file
    two.settings.load()                                                      # the defaults, pushed
    await two.sessions.load_record()                                         # what was open
    for _ in range(polls):                                                   # its reads
        await two.sessions.poll_once()
    return two


def pushed(rig) -> list:
    """The pushed rows: (key, number, recorded, words, orange, tone, group, attachable, actions, counts)."""
    return [(r["key"], r["number"], r["recorded"], r["words"], r["orange"], r["tone"], r["group"], r["attachable"],
             r["actions"], r["counts"]) for r in rig.hub.state()["rows"]]


def test_lost_sessions_are_drawn_at_their_place_asleep_and_never_orange(tmp_path):
    # Catches: a session open when the app stopped missing from the list (the person must remember it), drawn at
    # another place, drawn orange or counted in «n need you», offered stop, restart or delete, or mixed into
    # `rows()` (the bring, the delete and the cap read it as «listed by Claude Code»).
    rig = asyncio.run(restarted(tmp_path, before(), after()))
    asleep = (True, WORDS_ASLEEP, False, "dim", "ended", False, ["select", "hide", "rename"], None)  # recorded (C)
    a, b = pushed(rig)[0], pushed(rig)[3]                                    # the listed rows, as they are
    assert pushed(rig) == [a, (L, 2, *asleep), (KEY_I, 3, *asleep), b]       # at their place, by the first start
    assert (a[0], a[2], a[4], b[0], b[2]) == (A, False, True, B, False)      # A orange, B calm: both listed
    assert rig.hub.state()["need_you"] == 1                                  # A only
    assert [r.key for r in rig.sessions.rows()] == [A, B]                    # Claude Code's list, unchanged
    assert [r.key for r in rig.sessions.shown_rows()] == [A, L, KEY_I, B]    # what the person sees


def test_a_recorded_row_passed_over_shows_the_asleep_card_and_opens_no_pty(tmp_path):
    # Catches: a recorded row attached (it has no process: an attach would fail or start something), or shown as
    # «open in another terminal» (its kind is background, its id None for an interactive one).
    async def body():
        rig = await restarted(tmp_path, before(), after())                   # L and the interactive row drawn
        rig.join()                                                           # a page
        cards = []                                                           # the pane's card after each
        for key in (L, KEY_I):                                               # an arrow onto each
            answer = await rig.table.call("select", {"session": key}, PAGE_CALLER)  # the page's select
            await rig.settle()                                               # the attach rule
            await rig.sessions.poll_once()                                   # a poll: the card holds
            cards.append((answer["ok"], rig.hub.state()["terminal"]["card"]["kind"], rig.hub.view.selected))
        await rig.terminal.attach(rig.sessions.shown_rows()[1], explicit=True)  # the pane never attaches one
        return cards, rig.hub.state()["terminal"]["card"]["kind"], rig.ptys
    cards, explicit, ptys = asyncio.run(body())
    assert cards == [(True, "asleep", L), (True, "asleep", KEY_I)] and explicit == "asleep" and ptys == []


def test_a_session_that_ends_while_the_app_runs_is_not_drawn(tmp_path):
    # Catches: every session closed on purpose (an /exit, a closed terminal) left as a permanent asleep row.
    async def body():
        rig = await restarted(tmp_path, before(), after())                   # L and the interactive row drawn
        rig.cli.entries = [entry(A, startedAt=T + 300, **NEEDS)]             # B ends while the app watches
        await rig.sessions.poll_once()
        return [r.key for r in rig.sessions.shown_rows()]
    assert asyncio.run(body()) == [A, L, KEY_I]                              # B is gone, not asleep


def test_a_failed_or_misshapen_read_draws_nothing_new(tmp_path):
    # Catches: running sessions drawn asleep because their entries did not parse, or a read that failed taken for
    # the first whole read (everything open drawn asleep while it runs).
    async def body():
        one = Rig(tmp_path / "1", before())                                  # the first start
        await one.sessions.load_record()
        await one.sessions.poll_once()                                       # all open
        rig = Rig(tmp_path / "2", after())                                   # the app started again
        rig.adapters.record.record = one.adapters.record.record              # the same file
        await rig.sessions.load_record()
        seen = []                                                            # the shown keys after each read
        rig.cli.list_error = UNREAD                                          # the first read fails
        await rig.sessions.poll_once()
        seen.append([r.key for r in rig.sessions.shown_rows()])
        rig.cli.list_error, rig.cli.entries = None, after() + [{"kind": "remote"}]  # then a misshapen read
        await rig.sessions.poll_once()
        seen.append([r.key for r in rig.sessions.shown_rows()])
        rig.cli.entries = after()                                            # the first whole read
        await rig.sessions.poll_once()
        seen.append([r.key for r in rig.sessions.shown_rows()])
        rig.cli.list_error = UNREAD                                          # a failed read: nothing new, nothing gone
        await rig.sessions.poll_once()
        seen.append([r.key for r in rig.sessions.shown_rows()])
        rig.cli.list_error = None                                            # B's entry misshapen while it runs
        rig.cli.entries = [entry(A, startedAt=T + 300, **NEEDS), entry(B, startedAt=T + 100, state="parked")]
        await rig.sessions.poll_once()
        seen.append([r.key for r in rig.sessions.shown_rows()])
        return seen
    assert asyncio.run(body()) == [[], [A, B], [A, L, KEY_I, B], [L, KEY_I], [A, L, KEY_I]]


def test_a_row_restarted_while_the_app_was_down_keeps_its_place(tmp_path):
    # Catches: a row that moves at a new start of the app (its first start forgotten: «rows never move», 5.1, now
    # across restarts of the app too).
    async def body():
        first = [entry(A, startedAt=T + 100), entry(B, startedAt=T + 200)]  # B newer: on top
        then = [entry(A, startedAt=T + 900), entry(B, startedAt=T + 200)]   # A restarted: a newer `startedAt`
        rig = await restarted(tmp_path, first, then)
        return [r.key for r in rig.sessions.shown_rows()]
    assert asyncio.run(body()) == [B, A]                                     # A stays below B


def test_the_selection_follows_a_drawn_rows_conversation_to_its_listed_row(tmp_path):
    # Catches: the selection left on a key nobody lists once a drawn row's conversation is listed again under
    # another short id, or as a row of the other kind.
    async def follows(folder: str, listed_as: dict, selected: str) -> str:
        rig = await restarted(tmp_path / folder, before(), after())          # L and the interactive row drawn
        rig.hub.apply(lambda view: select(view, selected))                   # a drawn row selected
        rig.cli.entries = after() + [listed_as]                              # its conversation listed again
        await rig.sessions.poll_once()                                       # a whole read
        return rig.hub.view.selected
    async def body():
        moved = await follows("moved", entry("000000f1", sessionId=SID_L), L)  # another short id
        plain = await follows("plain", interactive(pid=7777, sessionId=SID_L), L)  # open in a plain terminal
        brought = await follows("brought", entry("000000f2", sessionId=I), KEY_I)  # the interactive one, in background
        return moved, plain, brought
    assert asyncio.run(body()) == ("000000f1", f"sid:{SID_L}", "000000f2")


def test_a_recorded_row_has_no_counts_and_its_folder_stays_known(tmp_path):
    # Catches: a git status run for an asleep row every ten seconds for good (its folder may be gone), or
    # New session forgetting a folder once every session in it is asleep.
    async def body():
        rig = await restarted(tmp_path, before(), after())                   # L drawn, in project-9
        folders_a = [f["path"] for f in rig.hub.state()["panels"]["folders"]]
        rig.hub.apply(lambda view: select(view, L))                          # L selected: its folder first
        await rig.sessions.poll_once()
        folders_l = [f["path"] for f in rig.hub.state()["panels"]["folders"]]
        return folders_a, folders_l, [r["counts"] for r in rig.hub.state()["rows"] if r["recorded"]]
    folders_a, folders_l, counts = asyncio.run(body())
    assert sorted(folders_a) == sorted(folders_l) == [f"/home/user/project-{n}" for n in (1, 2, 9)]  # each once
    assert folders_l[0] == "/home/user/project-9"  # the one in front first
    assert counts == [None, None]                                            # no git status for them
