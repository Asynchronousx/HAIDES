"""A window that asks before its closing ends somebody's work (`docs/sessions.md`, «When the window closes»), as a person
meets it in the app on a real desktop, on any system: a session of a coding CLI that nothing keeps waits for them; the box
names that one alone; Esc, and the session has the keys again; in a later life of the app it is in the list and runs again.
How the app is closed is each system's own (`story_macos.py`, `story_windows.py`).

The CLI is the made-up one once more (`other_cli.py`), described with no server and given an account in a folder of its own,
where none runs: its sessions end with their terminals on every system."""
from __future__ import annotations

from tests.e2e.test_window import until                                      # a page's condition
from tests.native import other_cli, steps                                    # the same program; the page's own controls
from tests.native.said import NotSo                                          # what is not so

NAME, LABEL = "alone", "On its own"                                          # as its file has them
TEXT = other_cli.THIRD.replace('name = "madeup"', f'name = "{NAME}"').replace('label = "Made up"', f'label = "{LABEL}"')
TITLE, KEEP, WORD = "Close HAIDES? 1 session stops", "keep it open", "needs you"  # what a person reads
CLOSE = ".closing-acts .act:last-child"                                      # the other button
BOX = """(() => { const b = document.querySelector('#app > .closing'); if (!b || b.hidden) return null;
  const all = (q) => [...b.querySelectorAll(q)].map((e) => e.innerText.replace(/\\s+/g, ' ').trim());
  return [all('.closing-title')[0], all('.closing-row'), b.contains(document.activeElement) ? all('.act.on')[0] : null]; })()"""
LOST = f"((window.__ade.state().closing || []).map((one) => one.words).join() === '{WORD}')"  # that one, no other
GONE = "(b => !!b && b.hidden && !!document.activeElement.closest('#term'))(document.querySelector('#app > .closing'))"


async def begun(person) -> None:
    """The CLI described by its person and added as an account; a session of it is started, and waits for them."""
    clis = person.world.settings / "clis"                                    # their own ones
    clis.mkdir(parents=True, exist_ok=True)                                  # the first of them
    (clis / f"{NAME}.toml").write_text(TEXT, encoding="utf-8")               # by its name
    person.alone = await other_cli.started(person.page, person.world.folder, NAME, LABEL, person.world.home / NAME)
    await waits(person)                                                      # from now on it would be lost


async def back(person) -> None:
    """In a later life of the app: its row, whose session runs again and waits for its person once more. What was said in
    it is not looked for: with no server the made-up one keeps that on the third host alone."""
    await steps.session_shown(person.page, person.alone)                     # opened again, as it is chosen
    await waits(person)                                                      # as in the life before


async def waits(person) -> None:
    """A line in it that makes it wait for its person; the app has told its window that closing would end that."""
    await other_cli.calls(person.page, person.alone)                         # its row says so
    await until(person.page.page, LOST, 10.0)                                # and the backend


async def asked(person, name: str) -> list:
    """The box stands there, for that one session, with the keys on its first button; what it says. A picture of it."""
    said = await until(person.page.page, BOX, 15.0)                          # drawn, in a window made for it as well
    await person.both(name)                                                  # as a person sees it
    if said[0] != TITLE or len(said[1]) != 1 or not said[1][0].endswith(WORD) or said[2] != KEEP:  # something else
        raise NotSo(f"the window asks something else: {said}")               # its words
    return said                                                              # a fact of the run


async def kept(person) -> None:
    """The box has gone, and the session, which waits as before, has the keys again."""
    await until(person.page.page, GONE, 5.0)                                 # hidden, the keys given back
    if (state := await person.page.page.eval(other_cli.state(person.alone))) != "blocked":  # it was ended, or answered
        raise NotSo(f"the session does not wait any more: {state}")          # said
