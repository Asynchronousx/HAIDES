"""Make the icon set from its drawings in `packaging/icons/src`, so that a change of a drawing makes it again.

    .venv/bin/python -m tests.shots.icons --to packaging/icons

Every name comes from `product.json`'s slug (here `<slug>`). The drawings: `<slug>.svg` (the 128-unit app icon),
`<slug>-16.svg`, `<slug>-24.svg`, `<slug>-32.svg` (hand-tuned, one unit one pixel), `<slug>-symbolic.svg` (one colour)
and `social-preview.svg`. Made, through headless Chrome (`tests/shots/chrome.py`), on a transparent ground:

- `hicolor/<N>x<N>/apps/<slug>.png` for the eight sizes, and the same bytes as `set/<N>x<N>.png` (the builder's folder):
  16, 24 and 32 from their own drawings at exactly one unit a pixel, never scaled; 48 to 512 from the app icon;
- `hicolor/scalable/apps/<slug>.svg` and `hicolor/symbolic/apps/<slug>-symbolic.svg`, copies of the drawings;
- `site/favicon.svg` (the app icon), `site/favicon-32.png` (the 32-unit drawing), `site/apple-touch-icon.png` (180,
  from the app icon), `site/social-preview.png` (1280 × 640);
- `large/1024x1024.png`, from the app icon: the one size an icon file of another system has beyond the set's
  (`packaging/icon_files.py`), kept out of `set/`, whose every size goes into a package;
- `SOURCES.sha256`: one line per drawing (`<sha256>  src/<name>`) and per made file (`<sha256>  <path>  from
  src/<name>`), sorted by path, which a check reads to know what each picture was drawn from.
"""
from __future__ import annotations

import argparse                                                              # --to
import asyncio                                                               # Chrome
import hashlib                                                               # the manifest
import json                                                                  # product.json
import sys                                                                   # the exit code
from pathlib import Path                                                     # files

from tests.shots import chrome                                               # the browser

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)                                  # the hicolor sizes
DRAWN = (16, 24, 32)                                                         # drawn by hand: never scaled
MANIFEST = "SOURCES.sha256"                                                  # what each file was made from


def slug() -> str:
    """The product's slug, as `product.json` writes it: every derived name starts with it."""
    return json.loads((REPO / "product.json").read_text(encoding="utf-8"))["slug"]  # e.g. `ade`


def plan(name: str) -> "list[tuple[str, str, tuple[int, int] | None]]":
    """Every made file: (its path, the drawing it comes from, its size in pixels, or None for a copy)."""
    rows = []                                                                # in the docstring's order
    for n in SIZES:                                                          # the eight
        source = f"src/{name}-{n}.svg" if n in DRAWN else f"src/{name}.svg"  # its own drawing, or the app icon
        rows += [(f"hicolor/{n}x{n}/apps/{name}.png", source, (n, n)), (f"set/{n}x{n}.png", source, (n, n))]
    rows += [(f"hicolor/scalable/apps/{name}.svg", f"src/{name}.svg", None),  # the copies
             (f"hicolor/symbolic/apps/{name}-symbolic.svg", f"src/{name}-symbolic.svg", None),
             ("site/favicon.svg", f"src/{name}.svg", None),
             ("site/favicon-32.png", f"src/{name}-32.svg", (32, 32)),        # the site's
             ("site/apple-touch-icon.png", f"src/{name}.svg", (180, 180)),
             ("site/social-preview.png", "src/social-preview.svg", (1280, 640)),
             ("large/1024x1024.png", f"src/{name}.svg", (1024, 1024))]       # beyond the set's sizes
    return rows                                                              # every file


def manifest(folder: Path, rows: "list[tuple[str, str, tuple[int, int] | None]]") -> str:
    """`SOURCES.sha256`'s text: each drawing of `src/` and each made file, by path, with its sha256."""
    digest = lambda rel: hashlib.sha256((folder / rel).read_bytes()).hexdigest()  # one file's
    lines = [f"{digest(f'src/{p.name}')}  src/{p.name}" for p in sorted((folder / "src").glob("*.svg"))]  # drawings
    lines += [f"{digest(path)}  {path}  from {source}" for path, source, _size in rows]  # made files
    return "\n".join(sorted(lines, key=lambda line: line.split("  ")[1])) + "\n"  # by path


async def make(folder: Path) -> int:
    """Every file of `plan` written under `folder`, then the manifest; the number of files written."""
    rows = plan(slug())                                                      # what to make
    made: "dict[tuple[str, tuple[int, int]], bytes]" = {}                    # one render per drawing and size
    async with chrome.browser() as browser:                                  # one Chrome for all
        for path, source, size in rows:                                      # each file
            target = folder / path                                           # where it goes
            target.parent.mkdir(parents=True, exist_ok=True)                 # its folder
            if size is None:                                                 # a copy of a drawing
                target.write_bytes((folder / source).read_bytes())           # byte for byte
                continue                                                     # the next
            if (source, size) not in made:                                   # not drawn yet
                svg = (folder / source).read_text(encoding="utf-8")          # the drawing
                made[(source, size)] = await chrome.png_of_svg(browser, svg, *size)  # one unit, or scaled
            target.write_bytes(made[(source, size)])                         # the PNG
    (folder / MANIFEST).write_text(manifest(folder, rows), encoding="utf-8")  # what came from what
    return len(rows)                                                         # files written


def main(argv: "list[str] | None" = None) -> int:
    """Parse `--to`, make the set; 0 when written."""
    parser = argparse.ArgumentParser(description="make the icon set from its drawings")  # the option
    parser.add_argument("--to", type=Path, required=True, help="the icons' folder, holding src/")
    args = parser.parse_args(argv)                                           # parsed
    count = asyncio.run(make(args.to))                                       # the set
    print(f"wrote {count} files and {MANIFEST} under {args.to}")             # said
    return 0                                                                 # done


if __name__ == "__main__":                                                   # `python -m tests.shots.icons`
    sys.exit(main())                                                         # 0
