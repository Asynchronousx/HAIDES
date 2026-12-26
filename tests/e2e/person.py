"""The automatic person: headless Chrome does on the app's page what a person does — types keys, clicks,
turns the wheel, resizes — and saves what eyes would judge as evidence: a text dump of the terminal's screen and a
PNG, numbered, in a folder of the test.

What it reads from the page is `window.__ade`, set by `js/main`: `state()`, `screen()`, `size()`,
`cell()` and `focus()`. It answers Claude Code's
dialogs only by the rules of `dialogs.py`. While the pane may show agent view nothing is sent: `blocked` is set
and only a fresh attach clears it.
"""
import asyncio                                                               # one loop
import json                                                                  # values written into page scripts
import re                                                                    # file-name safe dump names
import time                                                                  # deadlines
from pathlib import Path                                                     # the evidence folder

from tests.e2e.cdp import Chrome, Target                                     # the browser
from tests.e2e.dialogs import decide, dialog_open, prompt_kinds              # rules c, d, e

READY = "document.documentElement?.dataset.state === 'ready'"                 # `js/main` sets it on the first state


class AutoPerson:
    """Headless Chrome on the app's page, with a person's actions and the evidence of each."""
    REDRAW_PAUSE = 1.5                                                       # seconds a dialog takes to redraw

    def __init__(self, url: str, evidence: Path, profile: Path):
        """Nothing runs until `start()`. `evidence` takes the dumps; `profile` is Chrome's own folder."""
        self.url, self.dir = url, evidence                                   # the page; where evidence goes
        self.chrome = Chrome(profile)                                        # its own profile
        self.page: "Target | None" = None                                    # the main page
        self.blocked = False                                                 # the pane may show agent view
        self.answers: "list[dict]" = []                                      # every dialog answered (or not)
        self.queue: "list[dict]" = []                                        # what needs a person
        self.seq = 0                                                         # dump numbers

    async def start(self) -> None:
        """Start Chrome and open the page."""
        self.dir.mkdir(parents=True, exist_ok=True)                          # the evidence folder
        await self.chrome.start()                                            # headless
        self.page = await self.chrome.new_page(self.url)                     # the app's page

    async def stop(self) -> None:
        """Close Chrome."""
        await self.chrome.close()                                            # all pages and the process

    async def wait_ready(self, timeout: float = 30.0, page: "Target | None" = None) -> bool:
        """Wait until the page has drawn from a first pushed state; False at the deadline."""
        end = time.monotonic() + timeout                                     # bounded
        while time.monotonic() < end:                                        # until the deadline
            try:
                if await (page or self.page).eval(READY):                    # the store holds a state
                    return True                                              # booted
            except RuntimeError:                                             # still loading
                pass                                                         # asked again
            await asyncio.sleep(0.25)                                        # a pause
        return False                                                         # never booted

    async def state(self, page: "Target | None" = None):
        """The pushed state as the page holds it (`model/state.State`)."""
        return await (page or self.page).eval("window.__ade.state()")        # read from the store

    # ---- evidence -------------------------------------------------------------------------------------------
    async def front(self, page: "Target | None" = None) -> Target:
        """Bring a page to the front: a background page gets no animation frames, so its widget does not draw."""
        target = page or self.page                                           # which page
        if self.chrome.front is not target:                                  # another page is in front
            await target.send("Page.bringToFront")                           # this one now
            self.chrome.front = target                                       # remembered
            await asyncio.sleep(0.4)                                         # its queued writes are drawn
        return target                                                        # in front

    async def screen(self, page: "Target | None" = None) -> str:
        """The terminal's screen as text (the page brought to the front first)."""
        target = await self.front(page)                                      # drawn
        return await target.eval("window.__ade.screen()")                    # read from the widget's buffer

    async def shot(self, name: str, page: "Target | None" = None) -> Path:
        """Save a PNG of the page as `<nn>-<name>.png` and return its path."""
        self.seq += 1                                                        # in order
        path = self.dir / f"{self.seq:03d}-{re.sub(r'[^A-Za-z0-9_.-]+', '-', name)}.png"  # file-name safe
        path.write_bytes(await (await self.front(page)).screenshot())        # the picture
        return path                                                          # where it landed

    async def dump(self, name: str, page: "Target | None" = None) -> str:
        """Save the screen's text and a PNG as `<nn>-<name>.txt|.png`; the text is returned."""
        text = await self.screen(page)                                       # the text
        picture = await self.shot(name, page)                                # the picture, numbered
        picture.with_suffix(".txt").write_text(text + "\n", encoding="utf-8")  # the text beside it
        return text                                                          # what the rules read

    async def wait_screen(self, pred, timeout: float = 15.0, page: "Target | None" = None) -> "str | None":
        """Poll the screen until `pred(text)` holds; the text, or None at the deadline."""
        end = time.monotonic() + timeout                                     # bounded
        while time.monotonic() < end:                                        # until the deadline
            text = await self.screen(page)                                   # now
            if pred(text):                                                   # wanted
                return text                                                  # seen
            await asyncio.sleep(0.4)                                         # a pause
        return None                                                          # not seen

    # ---- input (refused while the pane may show agent view) ---------------------------------------------------
    def _check(self) -> None:
        """Nothing is sent while the pane may show agent view."""
        if self.blocked:                                                     # after ← or an unknown screen
            raise RuntimeError("the pane may show agent view: nothing is sent until it is attached again")

    async def key(self, key: str, modifiers: int = 0, page: "Target | None" = None) -> None:
        """One non-printing key (Enter, Escape, arrows…) or a chord."""
        self._check()                                                        # the agent-view rule
        await (await self.front(page)).key(key, modifiers)                   # through the page in front

    async def type(self, text: str, page: "Target | None" = None) -> None:
        """Printable text, key by key."""
        self._check()                                                        # the agent-view rule
        await (await self.front(page)).type_text(text)                       # through the page in front

    async def paste(self, text: str) -> None:
        """A paste event on the widget's textarea, as the browser fires it for Ctrl+Shift+V."""
        self._check()                                                        # the agent-view rule
        await self.page.eval("(() => { const t = document.querySelector('#term textarea'); const d = new DataTransfer(); "
                             f"d.setData('text/plain', {json.dumps(text)}); t.dispatchEvent(new ClipboardEvent('paste', "
                             "{clipboardData: d, bubbles: true, cancelable: true})); })()")  # the widget's own handler

    async def cell_xy(self, col: int, row: int, page: "Target | None" = None) -> "tuple[float, float]":
        """The pixel centre of a cell (0-based)."""
        cell = await (page or self.page).eval("window.__ade.cell()")         # origin and cell size
        return cell["x"] + (col + 0.5) * cell["w"], cell["y"] + (row + 0.5) * cell["h"]  # the centre

    async def click_cell(self, col: int, row: int, modifiers: int = 0, page: "Target | None" = None) -> None:
        """A click on a cell, with modifiers (Shift for a link)."""
        self._check()                                                        # the agent-view rule
        x, y = await self.cell_xy(col, row, page)                            # where
        await (await self.front(page)).mouse(x, y, modifiers)                # the click

    async def wheel(self, delta_y: float) -> None:
        """One wheel turn over the pane."""
        self._check()                                                        # the agent-view rule
        x, y = await self.cell_xy(10, 5)                                     # inside the pane
        await self.page.wheel(x, y, delta_y)                                 # the wheel

    async def resize_cols(self, cols: int, page: "Target | None" = None) -> int:
        """Resize the viewport until the widget fits `cols` columns (±1); the columns reached."""
        target, height, got = page or self.page, 800, 0                      # which page; fixed height; reached
        cell = await target.eval("window.__ade.cell()")                      # cell width
        width = int(cell["x"] * 2 + cols * cell["w"] + 12)                   # a first guess
        for _ in range(6):                                                   # a few corrections
            await target.viewport(width, height)                             # the new size
            await asyncio.sleep(0.6)                                         # fit, then the 120 ms report
            got = (await target.eval("window.__ade.size()"))["cols"]         # what the widget fitted
            if abs(got - cols) <= 1:                                         # close enough
                break                                                        # done
            width += int((cols - got) * cell["w"])                           # correct
        return got                                                           # the columns reached

    # ---- dialogs ------------------------------------------------------------------------------------------------
    async def answer(self, label: str, entry: dict, expect: "str | None", own: bool, row: str) -> str:
        """Rules c, d, e for what a session of this run waits for; returns the rule used."""
        await self.wait_screen(dialog_open, 8.0)                             # the dialog has been drawn
        screen = await self.dump(f"{row}-{label}-waiting")                   # always dumped first
        rule, answer = decide(screen, entry.get("waitingFor"), expect, own)  # the pure rule
        record = {"row": row, "label": label, "rule": rule, "answer": answer, "waitingFor": entry.get("waitingFor"),
                  **prompt_kinds(screen), "dump": f"{self.seq:03d}"}         # what was decided
        if answer == "yes":                                                  # rule c: Yes is the selected option
            await self.key("Enter")                                          # chosen
        elif answer == "no":                                                 # rule d: Esc declines
            await self.key("Escape")                                         # declined
        else:                                                                # rule e: nothing answered
            self.queue.append({"row": row, "label": label, "what": "a dialog the script does not recognise "
                               f"(waitingFor={entry.get('waitingFor')!r})", "dump": record["dump"]})
        await asyncio.sleep(self.REDRAW_PAUSE)                               # it redraws
        await self.dump(f"{row}-{label}-after-{rule}")                       # after
        self.answers.append(record)                                          # logged
        return rule                                                          # c, d or e

    def needs_person(self, row: str, what: str, how: str, minutes: int) -> str:
        """Queue a step only a person can do; the note written for the row."""
        self.queue.append({"row": row, "what": what, "how": how, "minutes": minutes})  # for the final report
        return f"needs a person: {what}"                                     # the note
