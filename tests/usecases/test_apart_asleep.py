"""A session that does not run, taken out into a window of its own (`usecases/apart_start`), in the real wiring over the
fakes: it is started there, by the rule a press on its row follows in the main window, and never opened there first; one
that cannot go out says why, and the log says it once."""
import asyncio                                                               # the app is one loop

from tests.usecases.apart_rig import A, B, ApartRig, Window, card, do, entry_of, refused  # the rig
from tests.usecases.held_app_rig import FOLDER, HeldApp                      # a CLI whose terminals the app keeps
from tests.usecases.rig import entry, interactive                            # listed sessions
from tests.usecases.wake_rig import resumed                                  # the resume lines run

L, M = "0000000c", "0000000d"                                                # two the app's record alone has
WHERE = "/home/user/project-9"                                               # their folder


def sid(key: str) -> str:
    """The conversation of `entry(key)`."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"


def lost(key: str, cwd: str = WHERE) -> dict:
    """One that did not run when the app stopped."""
    return entry(key, pid=None, cwd=cwd)


async def restarted(tmp_path) -> ApartRig:
    """The app over A and B, with L and M asleep in its record: the machine stopped since it listed them."""
    one = ApartRig(tmp_path / "1", [entry(A), entry(B), lost(L), lost(M, "/home/user/project-3")])
    await one.sessions.load_record()
    await one.sessions.poll_once()                                           # recorded, open
    two = ApartRig(tmp_path / "2")
    two.adapters.record.record = one.adapters.record.record                  # the same file
    await two.sessions.load_record()
    return await two.begin()


async def passes(rig, seconds: float = 6.0) -> None:
    """So much time, a read of the list every second."""
    for _ in range(int(seconds)):
        await rig.settle()
        await rig.clock.advance(1)
        await rig.sessions.poll_once()


def its_card(rig, key: str) -> "str | None":
    """The card in the session's own window, by its kind."""
    return (entry_of(rig, key)["terminal"]["card"] or {}).get("kind")


def opened(rig) -> list:
    """The session of each terminal opened, in order."""
    return [pty.opened.argv[-1] for pty in rig.ptys if pty.opened]


def refusals(rig) -> list:
    """The reasons in the log."""
    return [fields["reason"] for name, fields in rig.log.events if name == "apart.refused"]


def test_a_listed_one_that_sleeps_is_woken_in_its_own_window_alone(tmp_path):
    # Catches: a window refused for a session that sleeps; one opened in the main window first; a read of the list that
    # puts «asleep» over a start under way, or that gives it back before it runs.
    async def test():
        rig = await ApartRig(tmp_path, [entry(A), entry(B, pid=None)]).begin()
        assert await do(rig, "out", session=B, ask=True) == {"out": B, "refused": None}
        await do(rig, "out", session=B)
        assert its_card(rig, B) == "attaching" and rig.hub.view.selected == A  # the main window is as it was
        await rig.sessions.poll_once()                                       # before its window is there
        await rig.sessions.poll_once()
        assert its_card(rig, B) == "attaching" and opened(rig) == [A]       # nothing started for nobody
        Window(rig, B)
        await rig.settle()
        assert opened(rig) == [A, B] and rig.ptys[-1].opened.argv == ("claude", "attach", B)
        rig.cli.entries = [entry(A), entry(B)]                               # it runs now
        await passes(rig, 3)
        assert opened(rig) == [A, B] and entry_of(rig, B)["terminal"]["alive"] and card(rig) in (None, "attaching")
        rig.cli.entries = [entry(A), entry(B, pid=None)]                     # and stops: as any other from then on
        await passes(rig, 2)
        assert entry_of(rig, B) is None
    asyncio.run(test())


def test_two_of_the_record_alone_are_resumed_each_in_its_window_one_after_the_other(tmp_path):
    # Catches: a session of the record that cannot go out; two wakes at once, which the app has one
    # state for; the new row not followed; a wake in the main window beside it.
    async def test():
        rig = await restarted(tmp_path)
        new = {sid(L): "000000f1", sid(M): "000000f2"}                       # each comes back under another key
        begun, real, gate = [], rig.cli.run_resume, asyncio.Event()          # the first waits until both were looked at

        async def resume(line):
            """Listed once it was resumed."""
            begun.append(line.argv[2])
            await gate.wait()
            talk = line.argv[2]
            rig.cli.entries = [*rig.cli.entries, entry(new[talk], cwd=line.cwd, sessionId=talk)]
            return await real(line)
        rig.cli.run_resume = resume
        rig.cli.outcomes["resume"] = (0, "backgrounded", "")
        for key in (L, M):
            await do(rig, "out", session=key)
        for key in (L, M):
            Window(rig, key)
        await rig.settle()
        assert its_card(rig, L) == its_card(rig, M) == "waking"              # said in both, while one waits
        await do(rig, "select", session=L, now=True)                         # its row pressed in the main window
        assert card(rig) == "apart"
        await passes(rig, 3)
        assert begun == [sid(L)]                                             # the second waits for the first to end
        gate.set()
        await passes(rig, 8)
        assert [argv[2] for argv, _cwd in resumed(rig)] == [sid(L), sid(M)]  # once each
        for key in new.values():                                             # attached in its window, under its new key
            assert entry_of(rig, key)["terminal"]["kind"] == "attach" and opened(rig).count(key) == 1
        assert {one["id"] for one in rig.parent.apart} == {L, M}             # the same two windows
    asyncio.run(test())


def test_one_that_could_not_be_started_says_so_in_its_window_and_is_tried_again_there(tmp_path):
    # Catches: a window that closes over a failure, with its reason; ↵ on the card that does nothing.
    async def test():
        rig = await restarted(tmp_path)
        rig.cli.outcomes["resume"] = (1, "", "made-up refusal")
        await do(rig, "out", session=L)
        Window(rig, L)
        await passes(rig, 20)
        said = entry_of(rig, L)["terminal"]["card"]
        assert said["opens"] and said["kind"] and any("made-up refusal" in line for line in said["lines"])
        assert rig.hub.view.selected == A and card(rig) in (None, "attaching")  # the main window's own
        rig.cli.outcomes["resume"] = (0, "backgrounded", "", entry(L, cwd=WHERE))
        await do(rig, "out", session=L, open=True)                           # ↵ on its card
        await passes(rig, 8)
        assert entry_of(rig, L)["terminal"]["kind"] == "attach"
    asyncio.run(test())


def test_a_window_closed_puts_a_sleeping_one_in_the_history_and_it_starts_again_from_there(tmp_path):
    # Catches: a session lost because it never ran in its window.
    async def test():
        rig = await restarted(tmp_path)
        await do(rig, "out", session=L)
        rig.parent.put_away(L)                                               # its person closes it at once
        await passes(rig, 3)
        assert entry_of(rig, L) is None and [one["session_id"] for one in await do(rig, "history")] == [sid(L)]
        rig.cli.outcomes["resume"] = (0, "backgrounded", "", entry(L, cwd=WHERE))
        await do(rig, "restore", session_id=sid(L))
        await passes(rig, 4)
        assert rig.hub.view.selected == L and opened(rig)[-1] == L
    asyncio.run(test())


def test_one_of_a_cli_whose_terminals_the_app_keeps_starts_in_its_window_too(tmp_path):
    # Catches: a session of another CLI that goes out only while its terminal is open.
    async def test():
        first = await HeldApp(tmp_path).begin()
        first.join()
        key = await first.started()
        first.says("state=idle")
        first.tells("madeup", "--session", first.its(key).raw["id"], cwd=FOLDER)
        await first.passes(1)
        await first.end()
        app = await HeldApp(tmp_path, first).begin()
        await app.passes(1)
        app.join()
        assert app.its(key).pid is None and not app.terminals                # listed, its terminal closed
        await app.do("out", session=key)
        window = Window(app, key)
        await app.until(lambda: entry_of(app, key)["terminal"]["kind"] == "attach", 0.05)
        app.terminals[-1].emit(b"there ")
        await app.until(lambda: window.got().endswith(b"there "), 0.05)
        assert app.pane()["kind"] is None and len(app.terminals) == 1        # nothing of it in the main window
        await app.end()
    asyncio.run(test())


def test_what_cannot_go_out_says_why_and_the_log_says_it_once(tmp_path):
    # Catches: a refusal that nobody sees; a name in the log; a window that opens over a folder that is gone.
    async def test():
        rig = await ApartRig(tmp_path, [entry(A), interactive(), entry(B, pid=None, cwd="/home/user/no-such")]).begin()
        elsewhere = next(row.key for row in rig.sessions.shown_rows() if row.kind == "interactive")
        said = await do(rig, "out", session=elsewhere, ask=True)
        assert "is open in another terminal" in said["refused"] and refusals(rig) == ["open in another terminal"]
        assert "its folder is gone (/home/user/no-such)" in await refused(rig, "out", session=B)
        assert refusals(rig) == ["open in another terminal", "its folder is gone"]
        assert rig.parent.apart == [] and opened(rig) == [A]
        assert not [one for one in rig.log.events if one[0] == "apart.refused" and "made-up" in str(one)]
    asyncio.run(test())


def test_one_its_cli_cannot_take_up_again_stays(tmp_path):
    # Catches: a window opened over a session of the record that nothing can start.
    async def test():
        rig = await restarted(tmp_path)
        rig.backend.apart._start._offers = lambda row, what: False           # its CLI resumes nothing
        assert "takes no conversation up again" in await refused(rig, "out", session=L)
        assert rig.parent.apart == []
    asyncio.run(test())


def test_every_resume_of_a_window_is_the_lifecycles_and_its_refusal_is_said_there(tmp_path):
    # Catches: a second way to resume, past the checks of `Lifecycle.resume`; a refusal of it that nobody sees.
    async def test():
        rig, asked = await restarted(tmp_path), []

        async def resume(session_id, *_rest, **_more):
            """The one way, which refuses."""
            asked.append(session_id)
            raise ValueError("made-up check: it runs on another account")
        rig.backend.lifecycle.resume = resume
        await do(rig, "out", session=L)
        Window(rig, L)
        await passes(rig, 8)
        assert asked == [sid(L)] and resumed(rig) == []                      # nothing run beside it
        said = entry_of(rig, L)["terminal"]["card"]
        assert any("it runs on another account" in line for line in said["lines"]), said
    asyncio.run(test())
