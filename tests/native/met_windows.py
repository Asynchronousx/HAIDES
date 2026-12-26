"""What people met in the app on their own computers of the third host, looked at once more on a real desktop: a text of
another program pasted by Ctrl+V in a session of either CLI; a file shown in its folder by a window that comes to the
front; a shell that is narrower than its prompt beside a file, then wide again, then left for another session and shown
once more. A part of `story_windows.py`: `person` is its one."""
from __future__ import annotations

import asyncio                                                               # a pause
import time                                                                  # the bound

from tests.e2e.clip_page import right_press                                  # a right press
from tests.e2e.files_menu_page import FILE, row                              # the file pane's file; a row of the Files
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.shell_tab_page import TAB_SCREEN                              # the Shell tab
from tests.e2e.test_window import until                                      # a page's condition
from tests.native import desk_windows, other_cli, steps                      # the system; the other CLI; the page's controls
from tests.native.said import NotSo                                          # what is not so

GIVEN = "a text of another program: è ü € & \"two\" %PATH%"                  # as a person copies one
FILE_NAME, EXPLORER = "notes.txt", "CabinetWClass"                           # the checkout's one file; a window of Explorer
SHOW = """(() => { const e = [...document.querySelectorAll('.popup-menu .popup-line')].find((one) =>
  one.textContent === 'Show in File Explorer'); if (!e) return null; const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })()"""                # where its line in the row's menu stands
CHOSEN = ("@((New-Object -ComObject Shell.Application).Windows() | ForEach-Object "
          "{ $_.Document.SelectedItems() | ForEach-Object { $_.Path } })")   # what Explorer's windows have selected
# A prompt that takes the narrow pane's whole row and fourteen places of the next: what is typed after it stands on one row.
PROMPT = "$long = 'x' * ([Console]::WindowWidth + 9); function prompt { \"PS $long> \" }"


async def met(person, window) -> None:
    """All three, in a window with a session of each CLI."""
    story, answers = person.story, ((person.key, steps.answered(GIVEN)), (person.other, f"you said {GIVEN}"))  # who, how
    for key, answer in answers:                                              # Claude Code's stand-in, the other CLI's
        if key:                                                              # it is there
            with story.step(f"Ctrl+V pastes another program's text in a session ({key.partition('/')[0]})"):  # by its source
                await steps.session_shown(person.page, key)                  # in the pane
                await pasted(person, window, answer)                         # by the real keyboard
    with story.step("a file is shown in its folder, by a window that comes to the front"):  # before the app's own
        await steps.session_shown(person.page, person.key)                   # the first one again
        await in_its_folder(person, window)                                  # by the row's menu
    with story.step("a shell beside a file is typed into after its prompt, and again once another session was looked at"):
        await beside_a_file(person)                                          # narrower than its prompt


async def pasted(person, window, answer: str) -> None:
    """The clipboard's text in the session that is shown, by the system's keyboard; sent, and answered."""
    said = GIVEN.replace("'", "''")                                          # as PowerShell writes a text
    desk_windows.powershell(f"Set-Clipboard -Value '{said}'")                # another program's
    await steps.pressed(person.page, "#term")                                # the keys are the session's
    person.desk.bring(window), person.desk.press("ctrl", "V")                # as everywhere on this system
    if not await person.page.wait_screen(lambda text: GIVEN in text, 10.0):  # nothing came
        raise NotSo(f"it is not in the session: {await person.page.screen()!r}")  # what is there
    await person.both("pasted"), person.desk.press("enter")                  # sent
    if not await person.page.wait_screen(lambda text: answer in text, 20.0):  # not as it was given
        raise NotSo(f"no answer {answer!r}: {await person.page.screen()!r}")  # what is there


async def in_its_folder(person, window) -> None:
    """«Show in File Explorer» three times: with no window of Explorer, with that one open behind the app, as people had
    it, and with none any more. Each time Explorer must have the keys; that the file is selected is asked of the last two:
    the first window that Explorer opens after its person signed in may come without."""
    first, behind = await explorer_asked(person, window), await explorer_asked(person, window)  # then behind the app
    closed(person), person.story.fact("selected by a second press", behind)  # as its person closes it
    again = await explorer_asked(person, window)                             # a new one
    closed(person), person.desk.bring(window)                                # the app has the keys again
    person.story.fact("selected by the first press, and once more", [first, again])  # each as Explorer says it
    if not all(FILE_NAME in str(chosen) for chosen in (behind, again)):      # its folder alone
        raise NotSo(f"the file is not selected: {behind}, {again}")          # said


async def explorer_asked(person, window) -> object:
    """The entry of the row's menu, pressed by the real mouse; what Explorer has selected once it is in front."""
    person.desk.bring(window), await steps.list_shown(person.page)           # the app in front; the Files under the list
    await right_press(person.page, *await steps.middle(person.page, row(FILE_NAME)))  # its menu
    (x, y), (left, top) = await until(person.page.page, SHOW, 5.0), person.desk.corner(window)  # in the page, on the screen
    person.desk.click(left + x, top + y)                                     # pressed
    end = time.monotonic() + 20.0                                            # a first window takes its time
    while not explorers(person):                                             # until one has the keys
        if time.monotonic() > end:                                           # behind the app, or none
            raise NotSo(f"Explorer is not in front: {person.desk.in_front()} of {person.desk.windows()[:6]}")  # what is
        await asyncio.sleep(0.3)                                             # a pause
    end = time.monotonic() + 5.0                                             # its list is drawn after it
    while FILE_NAME not in str(chosen := desk_windows.asked(CHOSEN)) and time.monotonic() < end:  # selected last
        await asyncio.sleep(0.5)                                             # a pause
    person.seen("in-its-folder")                                             # as it stands then
    return chosen                                                            # paths, or none


def explorers(person) -> list:
    """Explorer's window, when it is the one that has the keys."""
    return [one for one in person.desk.windows() if one.kind == EXPLORER and one.handle == person.desk.in_front()]


def closed(person) -> None:
    """Explorer's window closed by the system's keys."""
    person.desk.bring(explorers(person)[0]), person.desk.press("alt", "F4"), time.sleep(1.0)  # gone


async def beside_a_file(person) -> None:
    """A prompt of one row, which a file opened beside it wraps onto a second one: a command typed there, one on the wide
    pane, one after another session was looked at. Each stands after its prompt. The one on the wide pane has a new prompt:
    in a wrapped one that is made wide again PowerShell's own line editor goes on at the column it had, in every terminal
    (`_initialX %= BufferWidth` in PSReadLine's `Render.cs`)."""
    await file_shown(person, True), await steps.shell_says(person.page, PROMPT)  # by the width that is left there
    await file_shown(person, False), await new_prompt(person)                # one of one row
    await file_shown(person, True), await typed_after_the_prompt(person, "narrow")  # on its second row now
    await file_shown(person, False), await new_prompt(person)                # not the wrapped one
    await typed_after_the_prompt(person, "wide")                             # on one row
    if person.other:                                                         # there is another one
        await steps.session_shown(person.page, person.other), await steps.session_shown(person.page, person.key)
        await typed_after_the_prompt(person, "again")                        # as it was left
    await steps.tab_chosen(person.page, "session")                           # back to the session


async def file_shown(person, there: bool) -> None:
    """The file opened beside the pane by a press on its row, or closed; the pane has its new width then."""
    page, wanted = person.page.page, f"'{FILE_NAME}'" if there else "null"   # the app's; what the pane then has
    _ = await steps.pressed(person.page, row(FILE_NAME)) if there else await command(page, "close-file", {})  # asked
    await until(page, f"{FILE} === {wanted}", 10.0), await asyncio.sleep(1.0)  # drawn


async def in_the_shell(person) -> None:
    """The Shell tab in front, with the keys."""
    await steps.tab_chosen(person.page, "shell"), await steps.pressed(person.page, "#shell-tab .shell-box")  # pressed
    await asyncio.sleep(1.0)                                                 # the shell knows its width


async def new_prompt(person) -> None:
    """An empty line sent: the shell writes its prompt again, at the width the pane has now."""
    await in_the_shell(person), await person.page.key("Enter"), await asyncio.sleep(1.0)  # written, and at rest


async def typed_after_the_prompt(person, word: str) -> None:
    """A command typed and sent; the row it stands on begins with the end of the prompt."""
    page = person.page.page                                                  # the app's
    await in_the_shell(person)                                               # the keys are its
    await page.type_text(f"echo {word}"), await asyncio.sleep(0.6)           # a person's pace
    typed = await page.eval(TAB_SCREEN)                                      # as it is drawn
    await person.both(f"shell-{word}"), await person.page.key("Enter")       # sent
    ran = await until(page, f"(s => s.split('\\n').includes('{word}') && s)({TAB_SCREEN})", 20.0)  # its answer, on a row alone
    person.story.fact(f"the shell, {word}", ran.strip().splitlines()[-6:])   # its last rows
    if f"x> echo {word}" not in typed or f"x> echo {word}" not in ran:       # over the prompt, or rows away from it
        raise NotSo(f"the command does not stand after its prompt: {typed}")  # said
