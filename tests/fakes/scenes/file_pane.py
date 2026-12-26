"""The scene `file_pane` (`--scene whole --scene file_pane`): what the file pane shows and puts in a session's input,
over the scene `whole`'s guide (`~/guide`, the row `0000000d`, selected by the checks).

- Files with no change, so that each opens as itself: `CODE` (numbered lines), `DOC` (a Markdown page with every form
  the pane draws, a picture of the folder among them), `PICTURE` (the README's own picture of the app), `PASTED` (a
  Markdown page written to do harm: programs, pictures and addresses from elsewhere, links out of the folder, one of
  them through `docs/shared`, which leads out of the checkout), `LONG` (a Markdown page of more headings than are
  drawn), `HUGE` (one longer than what is read of a file).
- Pictures, all in `docs/images`: `PLAN`, `STEPS` and `SKETCH` (a small JPEG, a GIF of two frames, a WebP), `INK` (black
  ink with no ground under it), `TALL` (higher than the pane), `BOMB` (a hundred bytes that say 50,000 × 50,000), `CUT` (a
  JPEG without its pixels), `DRAWING` (an SVG with programs in it). `LOGO` is a picture changed against HEAD (the scene
  `diff`), `ARCHIVE` neither text nor picture, and `ALBUM` a Markdown page of pictures.
- `APPROVAL`: a second session of the same folder, which waits for an approval: nothing may be typed into it.
- Every attach runs a stand-in (`INPUT`) that behaves as a program with an input box does: raw, no echo, bracketed
  paste asked for, what is typed drawn between two rules at the bottom, and every byte it reads recorded in
  `typed-<n>.bin` of the app's folder (n counts the attaches), the paste's own marks included. Three keys of its own,
  for the checks (none that a browser keeps for itself): Ctrl+P takes the paste mode back (or asks for it again), Ctrl+G
  gives the window the title of Claude Code's agent view, Ctrl+E has the watcher tell that `CHANGED` was written again
  (the scene sees the key on its way to the stand-in, through the real adapter's one write).

Every name, line and value is made up.

    .venv/bin/python -m tests.fakes.app --scene whole --scene file_pane
"""
from __future__ import annotations

import itertools                                                             # the attaches, numbered
import sys                                                                   # the stand-in's interpreter
from pathlib import Path                                                     # the app's folder; the picture

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from ade.model.tree import MODIFIED, FsEvent                                 # what the watcher tells
from tests.fakes.app import CatPty                                           # the app's own stand-ins
from tests.fakes.scenes.diff import GUIDE                                    # the guide's folder
from tests.unit.model import picture_rig as made                             # small pictures, and files that lie

REPO = Path(__file__).resolve().parents[3]                                   # the repository
APPROVAL = "00000021"                                                        # the row that waits for an approval
CODE, DOC, PICTURE = "guide/pages.py", "docs/writing.md", "docs/images/window.png"  # opened by the checks
PASTED, LONG, HUGE = "docs/pasted.md", "docs/long.md", "docs/huge.md"        # to do harm; many pieces; over 1 MB
PLAN, STEPS, SKETCH = "docs/images/plan.jpg", "docs/images/steps.gif", "docs/images/sketch.webp"  # small ones
INK, BOMB, CUT = "docs/images/ink.png", "docs/images/bomb.png", "docs/images/cut.jpg"  # no ground; a lie; no pixel
DRAWING, ARCHIVE, ALBUM = "docs/images/drawing.svg", "docs/pages.pak", "docs/album.md"  # text; neither; a page of them
TALL, LOGO = "docs/images/tall.png", "assets/logo.png"                       # higher than the pane; a changed picture
CHANGED = "guide/build.py"                                                   # changed against HEAD (the scene `diff`)
TITLE = "2 awaiting input · claude agents"                                   # as Claude Code's agent view names its window
CODE_TEXT = '''"""The pages of the guide, in the order they are read."""
from pathlib import Path

ORDER = ("start", "links", "style")
SUFFIX = ".md"


def pages(folder: Path) -> list[Path]:
    """Every page of `folder`, the ordered ones first."""
    found = sorted(folder.glob(f"*{SUFFIX}"))
    known = [folder / f"{name}{SUFFIX}" for name in ORDER]
    first = [page for page in known if page in found]
    return first + [page for page in found if page not in first]


def title(page: Path) -> str:
    """The page's first heading, or its name."""
    for line in page.read_text().splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return page.stem


def missing(folder: Path) -> list[str]:
    """The ordered pages that are not there."""
    return [name for name in ORDER
            if not (folder / f"{name}{SUFFIX}").exists()]


def index(folder: Path) -> str:
    """The table of contents, one line a page."""
    lines = [f"- [{title(page)}]({page.name})" for page in pages(folder)]
    return "\\n".join(lines) + "\\n"
'''
DOC_TEXT = """# Writing a page

A page answers **one question**, in the words of the person who asks it. The *order* of the pages is in
[`guide/pages.py`](../guide/pages.py); the tone is in [the style page](style.md).

## Before you start

1. Read the page as it is.
2. Write down what a reader must be able to do.
3. Then change the text.
   - one change at a time
   - the example first

- [x] the example runs
- [ ] the links open
- [ ] ~~a glossary~~ (left out: nobody asked)

> A page that needs a second page to be understood is half a page.
> Join them.

## The example

```python
def page(name: str) -> str:
    \"\"\"One page, as text.\"\"\"
    return (ROOT / f"{name}.md").read_text()  # as written
```

| part | what it holds | length |
|:-----|:--------------|-------:|
| head | the question  |      1 |
| body | the answer    |     20 |
| end  | what is next  |      3 |

![The window with a page open](images/window.png)

---

More in [the public guide](https://example.com/guide). A tag such as <kbd>Esc</kbd> stays as it is written.
"""
PASTED_TEXT = """# Notes, pasted

<script>window.__ran = "script"</script>
<img src="https://example.com/pixel.png" onerror="window.__ran = 'onerror'">
<a id="app" href="javascript:window.__ran = 'a'" onclick="window.__ran = 'onclick'">press here</a>
<style>body { display: none }</style>

Words, then <img src=x onerror="window.__ran = 'inline'"> and <svg onload="window.__ran = 'onload'"></svg>.

[a program](javascript:window.__ran='link'), [data](data:text/html,made-up), [the disk](file:///etc/hostname),
[out](../../secret.txt), [through a link](shared/secret.txt).

![a pixel](https://example.com/pixel.png) ![a picture out](../../secret.png)

[Down](#app), [nowhere](#nowhere).

""" + "".join(f"{n}. a made-up line\n" for n in range(1, 81)) + """
# app

The end.
"""
DRAWING_TEXT = """<svg xmlns="http://www.w3.org/2000/svg" width="96" height="60" onload="window.__ran = 'svg'">
  <script>window.__ran = "svg script"</script>
  <image href="https://example.com/pixel.png" width="1" height="1"/>
  <rect x="12" y="12" width="36" height="36" fill="none" stroke="#14b8b8"/>
</svg>
"""
ALBUM_TEXT = """# Pictures

![the window](images/window.png)

A small one, ![the sketch](images/sketch.webp), in a line; one in a link, [![the steps](images/steps.gif)](https://example.com/steps).

![too many pixels](images/bomb.png) ![a drawing](images/drawing.svg) ![no such file](images/none.png)
![out](shared/secret.png) ![a pixel](https://example.com/pixel.png)
"""
INPUT = r'''
import fcntl, os, signal, struct, sys, termios, tty
tty.setraw(0)
typed, paste = "", True
LINES = ["> made-up prompt: write the api guide from the notes in docs/",
         "  made-up reply: the guide has four sections; two files changed", "",
         "> made-up prompt: put the pages in the order they are read",
         "  made-up reply: done; the order is in guide/pages.py", ""]
def draw(*_):
    rows, cols = struct.unpack("hhhh", fcntl.ioctl(0, termios.TIOCGWINSZ, bytes(8)))[:2]
    rule = "\x1b[90m" + "\u2500" * cols + "\x1b[39m"
    body = "\r\n".join(line[:cols] for line in LINES)
    box = f"\x1b[{max(rows - 3, 1)};1H{rule}\r\n\x1b[2K> {typed[-(cols - 3):]}\r\n{rule}\x1b[{max(rows - 2, 2)};{min(3 + len(typed), cols)}H"
    os.write(1, ("\x1b[?25l\x1b[2J\x1b[H" + body + box + "\x1b[?25h").encode())
signal.signal(signal.SIGWINCH, draw)
os.write(1, b"\x1b[?2004h")
draw()
while True:
    data = os.read(0, 65536)
    with open(sys.argv[1], "ab") as told:
        told.write(data)
    if data == b"\x10":
        paste = not paste
        os.write(1, b"\x1b[?2004h" if paste else b"\x1b[?2004l")
    if data == b"\x07":
        os.write(1, ("\x1b]0;" + sys.argv[2] + "\x07").encode())
    text = data.replace(b"\x1b[200~", b"").replace(b"\x1b[201~", b"").decode("utf-8", "replace")
    typed += "".join(c for c in text if c.isprintable())
    draw()
'''


class InputPty(CatPty):
    """An attach that shows an input box and records what it is given; a launch stays the fake app's own."""
    opens = itertools.count(1)                                               # every attach of the scene, numbered

    def __init__(self, root: Path, written):
        """Nothing runs until `open`; `written` is called at each Ctrl+E."""
        super().__init__(root)                                               # the app's folder
        self._written = written                                              # a file written on the guide's disk

    def feed_pty(self, data: bytes) -> None:
        """The person's bytes, written as the real adapter writes them; Ctrl+E is also a write of `CHANGED`."""
        super().feed_pty(data)                                               # the one write, unchanged
        if data == b"\x05":                                                  # Ctrl+E
            self._written()                                                  # the file written under the page

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Run the stand-in in the app's folder, its recording named by its number."""
        if "--bg" in argv:                                                   # a person's start
            return await super().open(argv, cwd, env, cols, rows)            # prints, and ends
        told = self._root / f"typed-{next(self.opens)}.bin"                  # what it reads
        line = (sys.executable, "-I", "-c", INPUT, str(told), TITLE)         # the box, in Python
        await Pty.open(self, line, str(self._root), env, cols, rows)         # the real adapter does the rest


def waiting() -> dict:
    """The session that asks for an approval, as Claude Code lists it."""
    return {"pid": 4100021, "id": APPROVAL, "cwd": GUIDE, "kind": "background", "startedAt": 1794508750000,
            "sessionId": f"00000000-0000-4000-8000-{int(APPROVAL, 16):012x}", "name": "rename the pages",
            "status": "waiting", "state": "blocked", "waitingFor": "permission prompt"}  # the recorded field order


def ink(x: int, y: int) -> bytes:
    """Three boxes and the lines between them: black, or nothing at all."""
    column, across = divmod(x, 160)                                          # one box a column
    side = across in range(20, 24) or across in range(136, 140) or y in range(60, 64) or y in range(176, 180)  # its four
    box = side and 20 <= across < 140 and 60 <= y < 180                      # inside its own square
    joined = 118 <= y < 122 and (column > 0 and across < 20 or column < 2 and across >= 140)  # to the next one
    return b"\0\0\0\xff" if box or joined else bytes(4)                      # ink, or no ground


def pictures(fs) -> None:
    """The scene's pictures on the guide's disk, and what is not one."""
    fs.add_file(f"{GUIDE}/{PICTURE}", (REPO / "docs" / "images" / "window.png").read_bytes())  # a real picture
    fs.add_file(f"{GUIDE}/{PLAN}", made.JPEG), fs.add_file(f"{GUIDE}/{STEPS}", made.GIF)  # small ones
    fs.add_file(f"{GUIDE}/{SKETCH}", made.WEBP), fs.add_file(f"{GUIDE}/{INK}", made.png(480, 240, ink))
    teal = lambda x, y: b"\x14\xb8\xb8\xff"                                 # one colour
    fs.add_file(f"{GUIDE}/{TALL}", made.png(40, 1600, teal)), fs.add_file(f"{GUIDE}/{LOGO}", made.png(64, 40, teal))
    fs.add_file(f"{GUIDE}/{BOMB}", made.png(50_000, 50_000))                 # no memory has it
    fs.add_file(f"{GUIDE}/{CUT}", made.JPEG[:made.JPEG.index(b"\xff\xda")])  # its header whole, not one pixel
    fs.add_file(f"{GUIDE}/{DRAWING}", DRAWING_TEXT), fs.add_file(f"{GUIDE}/{ALBUM}", ALBUM_TEXT)  # two texts
    fs.add_file(f"{GUIDE}/{ARCHIVE}", b"PAK\x04\0\0made-up\0")               # neither
    fs.add_file("/home/user/elsewhere/secret.png", made.png(9, 9))           # outside the checkout


def prepare(adapters, root: Path) -> None:
    """The files on the guide's disk, the waiting session in the list, the input box in the pane."""
    fs = adapters.fs                                                         # the scene `whole`'s disk
    fs.add_file(f"{GUIDE}/{CODE}", CODE_TEXT)                                # numbered lines
    fs.add_file(f"{GUIDE}/{DOC}", DOC_TEXT)                                  # every form the pane draws
    pictures(fs)                                                             # of every kind
    fs.add_file(f"{GUIDE}/{PASTED}", PASTED_TEXT)                            # nothing of it may run or load
    fs.add_file(f"{GUIDE}/{LONG}", "# A made-up heading\n" * 4_100)          # the pane draws 4,000 pieces at most
    fs.add_file(f"{GUIDE}/{HUGE}", ("made-up words " * 80 + "\n") * 1_000)   # 1.1 MB, in a few long lines
    fs.add_file("/home/user/elsewhere/secret.txt", "a made-up secret\n")     # outside the checkout
    fs.add_link(f"{GUIDE}/docs/shared", "/home/user/elsewhere")              # a link inside that leads there
    adapters.file_manager.there.add(f"{GUIDE}/docs/style.md")                # a page's link shows it in its folder
    adapters.cli.entries = [*adapters.cli.entries, waiting()]                # listed from the next read on
    written = lambda: adapters.watch.push(FsEvent(MODIFIED, f"{GUIDE}/{CHANGED}"))  # as the real watcher tells it
    adapters.new_pty = lambda: InputPty(root, written)                       # the stand-in above
