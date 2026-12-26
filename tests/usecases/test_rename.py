"""`rename` through the table over the fakes, and `--name` on every resume the app makes («`--name` on a resume
names the entry that resume starts»): the label is the
app's own, kept in the record, the row's name where it is drawn, the pane's line and a notification's title; a wake
and a bring of a labelled conversation pass `--name <label>`, an unlabelled one and a start pass none. The app types
nothing into a session. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.rig import entry                                         # made-up entries
from tests.usecases.test_hide import LOW, MID, TOP, sid, three               # three listed rows
from tests.usecases.test_recorded_rows import KEY_I, L, SID_L, after, before, restarted  # asleep rows
from tests.usecases.wake_rig import BROUGHT, DARK, KEY, PID, S, bring, ready, resumed, until_done  # a bring

WOKEN_L = entry(L, pid=6161, cwd="/home/user/project-9", sessionId=SID_L, state="blocked", status="idle",
                startedAt=1794508000990)                                     # L back under its own short id


def pushed(rig, key: str) -> dict:
    """The pushed row of `key`."""
    return next(r for r in rig.hub.state()["rows"] if r["key"] == key)       # as the page draws it


def test_a_rename_is_the_row_s_name_the_pane_s_line_and_an_empty_label_gives_claude_code_s_name_back(tmp_path):
    # Catches: a label kept off the pushed row (the pane's line reads its `name`), Claude Code's own name
    # lost, the label never cleared, or anything typed into the session (the app types nothing).
    async def body():
        rig = await three(tmp_path)
        named = await rig.table.call("rename", {"session": MID, "label": "my parser"}, PAGE_CALLER)
        first = pushed(rig, MID)                                             # as pushed after the rename
        label = rig.adapters.record.record.entries[sid(MID)].label           # kept in the record
        back = await rig.table.call("rename", {"session": MID, "label": ""}, PAGE_CALLER)
        return named["ok"], (first["name"], first["listed_name"]), label, back["ok"], pushed(rig, MID)["name"], \
            rig.adapters.record.record.entries[sid(MID)].label, rig.fed()
    ok, names, label, ok_back, name_back, label_back, fed = asyncio.run(body())
    assert ok and names == ("my parser", "made-up text 0000000b") and label == "my parser"
    assert ok_back and name_back == "made-up text 0000000b" and label_back is None and fed == []


def test_every_command_finds_a_session_by_the_name_that_the_person_gave_it(tmp_path):
    # Catches: a name that the list shows and no command knows.
    async def body():
        rig = await three(tmp_path)
        await rig.table.call("rename", {"session": MID, "label": "my parser"}, PAGE_CALLER)
        found = []
        for name in ("my parser", "made-up text 0000000b"):                  # the new one, and the one underneath
            await rig.table.call("select", {"session": TOP}, PAGE_CALLER)
            found.append((await rig.table.call("select", {"session": name}, PAGE_CALLER))["ok"] and rig.hub.view.selected)
        return found
    assert asyncio.run(body()) == [MID, MID]


def test_a_label_out_of_bounds_is_refused_in_words_and_nothing_changes(tmp_path):
    # Catches: a label of another row's id or name, or one `claude` reads as an option, accepted.
    async def body():
        rig = await three(tmp_path)
        answers = [await rig.table.call("rename", {"session": MID, "label": text}, PAGE_CALLER)
                   for text in ("x" * 81, "-x", TOP, "made-up text 0000000a")]
        return [a.get("error") for a in answers], rig.adapters.record.record.entries[sid(MID)].label
    errors, label = asyncio.run(body())
    assert errors == ["rename: a label is at most 80 characters, not 81",
                      "rename: a label never starts with «-» (Claude Code would read it as an option)",
                      f"rename: «{TOP}» already names a listed session (its id, key or name)",
                      "rename: «made-up text 0000000a» already names a listed session (its id, key or name)"]
    assert label is None


def test_a_notification_s_title_is_the_label(tmp_path):
    # Catches: «made-up text 0000000b finished» shown for a row the person named otherwise.
    async def body():
        rig = await three(tmp_path)                                          # MID at work
        await rig.table.call("rename", {"session": MID, "label": "my parser"}, PAGE_CALLER)
        rig.cli.entries = [entry(TOP), entry(MID), entry(LOW)]               # MID's turn now
        await rig.sessions.poll_once()
        return [e["title"] for e in rig.hub.state()["events"]]
    assert asyncio.run(body()) == ["my parser finished"]


async def woken(rig, key: str) -> list:
    """A click on the asleep row `key`, its wake run to its end on the clock; the resume lines."""
    await rig.table.call("select", {"session": key, "now": True}, PAGE_CALLER)  # the wake starts
    for _ in range(12):                                                      # its reads, on the clock
        await rig.settle()
        await rig.clock.advance(0.5)
    return resumed(rig)                                                      # what ran


def test_a_wake_passes_the_label_as_name_and_an_unlabelled_one_its_own(tmp_path):
    # Catches: a woken session that loses its label to Claude Code's name, or one without a label that wakes under
    # another name than the conversation's own.
    async def body():
        named = await restarted(tmp_path / "a", before(), after())           # L asleep
        named.adapters.process_end.cli = named.cli
        named.join()
        await named.table.call("rename", {"session": L, "label": "asleep one"}, PAGE_CALLER)  # an asleep row's label
        named.cli.outcomes["resume"] = (0, f"backgrounded · {L}\n", "", WOKEN_L)
        plain = await restarted(tmp_path / "b", before(), after())           # the same, unlabelled
        plain.adapters.process_end.cli = plain.cli
        plain.join()
        plain.cli.outcomes["resume"] = (0, f"backgrounded · {L}\n", "", WOKEN_L)
        return await woken(named, L), await woken(plain, L)
    labelled, unlabelled = asyncio.run(body())
    assert labelled == [(["claude", "--resume", SID_L, "--bg", "--name", "asleep one", "--settings", DARK],
                         "/home/user/project-9")]
    assert unlabelled == [(["claude", "--resume", SID_L, "--bg", "--name", "made-up text 0000000c", "--settings", DARK],
                           "/home/user/project-9")]


def test_a_bring_of_a_labelled_row_passes_its_label_as_name(tmp_path):
    # Catches: a session brought from another terminal that loses its label to Claude Code's name.
    async def body():
        rig = await ready(tmp_path)                                          # S, another terminal's, selected
        await rig.table.call("rename", {"session": KEY, "label": "from my terminal"}, PAGE_CALLER)
        rig.cli.outcomes["resume"] = (0, "backgrounded · 000000b1\n", "", BROUGHT)
        task = bring(rig)                                                    # the second press
        await rig.settle()
        rig.cli.entries = [e for e in rig.cli.entries if e.get("pid") != PID]  # it ended there
        await until_done(rig, task)
        return resumed(rig)
    assert asyncio.run(body()) == [(["claude", "--resume", S, "--bg", "--name", "from my terminal", "--settings",
                                     DARK], "/home/user/project-2")]


def test_a_start_from_the_panel_passes_no_name(tmp_path):
    # Also holds: a start passes no name (the panel has no name field, «refused already»), labels or not.
    async def body():
        rig = await three(tmp_path)
        await rig.table.call("rename", {"session": MID, "label": "my parser"}, PAGE_CALLER)
        rig.join()
        start = asyncio.create_task(rig.table.call("start", {"folder": "/home/user/project-1", "model": "haiku",
                                                             "effort": "low"}, PAGE_CALLER))
        await rig.settle()
        launched = list(rig.pty.opened.argv)                                 # the launch in the pane
        rig.pty.end(0)
        await until_done(rig, start)
        return launched
    launched = asyncio.run(body())
    assert "--name" not in launched and launched[:2] == ["claude", "--bg"]
