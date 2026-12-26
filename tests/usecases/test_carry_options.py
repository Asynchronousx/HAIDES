"""What a session was started with goes along to another account (`usecases/carry_same`): never less careful there
unsaid, and where a row there keeps other options, a copy on its person's second press."""
import pytest

from ade.model.same_conversation import NOT_KNOWN, Stood
from tests.usecases.carry_rig import HOME_ONE, on_a_loop
from tests.usecases.test_carry_same import HERE, THERE, begun, refused

LESS, MORE = ("--less", "x"), ("--more",)                                    # as the fake account judges them


async def _was_there(rig, kept, **stands):
    """There and back once, so that a row rests there: woken with `kept`; it stands here with `stands`."""
    await rig.carry()
    await rig.carry(to=HOME_ONE, key=THERE)
    row = next(one for one in rig.two.rows if one.session_id == rig.talk)
    rig.two.same.kept[row.key] = Stood("default", keeps=True, folder=row.cwd, more=kept)
    here = next(one for one in rig.one.rows if one.session_id == rig.talk)
    rig.one.same.stands[rig.talk] = Stood("default", folder=here.cwd, **stands)


@on_a_loop
async def test_a_row_there_with_other_options_is_not_woken_and_a_second_press_makes_a_copy(tmp_path):
    """Which option is said; nothing was stopped; the copy has all of it, and the one it came from is in the History."""
    rig = await begun(tmp_path)
    await _was_there(rig, (), more=(LESS, MORE))
    lines = len(rig.two.lines)
    said = await refused(rig)
    assert "--less" in said and "--more" not in said and "as a copy" in said and len(rig.two.lines) == lines
    assert [(row.key, row.pid is not None) for row in rig.drawn()] == [(HERE, True)]
    await rig.carry()
    assert rig.two.lines[-1].argv[3:] == ("default", "--less", "--more") and "as a copy" in " ".join(rig.terminal.kept.values())


@on_a_loop
async def test_one_that_could_do_less_there_goes_and_it_is_said(tmp_path):
    """No restriction is lost."""
    rig = await begun(tmp_path)
    await _was_there(rig, (LESS,), more=(LESS, MORE))
    new = await rig.carry()
    assert new.key == THERE and "goes on without --more" in rig.terminal.kept[THERE]


@pytest.mark.parametrize("side", ("here", "there"))
@on_a_loop
async def test_options_that_cannot_be_read_stop_the_move(tmp_path, side):
    """Not known is never «none»."""
    rig = await begun(tmp_path)
    await _was_there(rig, None if side == "there" else (), more=None if side == "here" else ())
    assert NOT_KNOWN.partition("}")[2] in await refused(rig)


@on_a_loop
async def test_two_words_on_its_mode_are_said(tmp_path):
    """The more careful one counts."""
    rig = await begun(tmp_path)
    rig.one.same.stands[rig.talk] = Stood("plan", folder=rig.one.rows[0].cwd, other="acceptEdits")
    await rig.carry()
    assert "stands in «plan»: «accept edits» was noted" in rig.terminal.kept[THERE]
