"""The pictures' table and what the script gives the fake app, read without starting anything: the eleven names the
documents show; no window larger than 1440 × 900; nothing typed that draws Claude Code's banner, mascot or spinner;
an environment of four variables, all one folder the script made; and each picture made is a PNG of its row's size,
small enough for a README. Privacy is proved at the source: every text the table types and every scene it names holds
no path of a real home (only the fakes' made-up `/home/user`) and, where this machine's private markers exist, none of
them. The pixels themselves are a person's to look at. Expected values written out.
"""
import ast                                                                   # a scene's imports
import importlib.util                                                        # the private markers, when present
import re                                                                    # real homes
import struct                                                                # a PNG's width and height
import sys                                                                   # the private tools' folder
from pathlib import Path                                                     # files

from tests.shots import frames, guide_images                                 # under test: the table, the script

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
NAMES = ("window.png", "palette-haides.png", "palette-haides-light.png", "palette-dark.png", "palette-light.png",
         "import.png", "new-session.png", "session-alone.png", "diff.png", "files.png", "about.png")  # the contract
GLYPHS = ("▐", "▛", "█", "▜", "▌", "▘", "▝", "✻", "✳", "✶", "✢", "*")         # Claude Code's mascot and spinner
HEADER = ("Claude Code v", "Welcome back")                                   # its launch header's words
REAL_HOME = re.compile(r"(?<![\w.~])/(?:var/home|home|Users|root)/(?!user\b)[\w.-]+")  # any home but the fakes'


def test_the_table_names_the_eleven_pictures_at_window_sizes_and_types_nothing_of_claude_codes_screen():
    # Catches: a picture renamed under the documents, a window larger than the documents allow, or a frame that
    # would draw Claude Code's launch header, its mascot or its spinner.
    assert frames.names() == NAMES                                           # in order
    assert all(f.size[0] <= 1440 and f.size[1] <= 900 for f in frames.FRAMES)  # at most the large window
    assert {f.palette for f in frames.FRAMES} == {"haides", "haides-light", "dark", "light"}  # the four
    texts = frames.typed()                                                   # every typed or posted text
    assert texts and not [t for t in texts if any(g in t for g in GLYPHS + HEADER)], texts
    assert all(line.startswith(">") for f in frames.FRAMES for what, line in f.steps if what == "type")


def test_the_fake_app_gets_four_variables_all_one_folder_of_the_scripts(tmp_path):
    # Catches: the caller's HOME or XDG folders passed through, so that the fake app could write into the person's
    # own settings or data folders.
    assert guide_images.app_env(tmp_path) == {"HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path),
                                              "XDG_DATA_HOME": str(tmp_path), "XDG_RUNTIME_DIR": str(tmp_path)}


def test_each_picture_is_a_png_of_its_rows_size_and_small():
    # Catches: a picture of another size than its row (blurred in the README) or one too heavy for a page.
    total = 0                                                                # bytes in all
    for frame in frames.FRAMES:                                              # each row
        path = REPO / "docs" / "images" / frame.name                         # its picture
        data = path.read_bytes()                                             # its bytes
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == frame.size, frame.name
        assert len(data) <= 160 * 1024, (frame.name, len(data))              # at most 160 KB
        total += len(data)                                                   # counted
    assert total <= 1600 * 1024, total                                       # at most 1.6 MB in all


def scene_sources(names: "set[str]") -> "dict[str, str]":
    """The source of each named scene (a dotted name is a module's) and of every scene it imports from
    `tests.fakes.scenes`, by file name."""
    out, todo = {}, list(names)                                              # read; to read
    while todo:                                                              # until every import is read
        name = todo.pop()                                                    # one scene
        rel = f"{name.replace('.', '/')}.py" if "." in name else f"tests/fakes/scenes/{name}.py"  # its file
        if rel in out:                                                       # read already
            continue                                                         # the next
        out[rel] = (REPO / rel).read_text(encoding="utf-8")                  # its source
        for node in ast.walk(ast.parse(out[rel])):                           # its imports
            if isinstance(node, ast.ImportFrom) and node.module == "tests.fakes.scenes":  # other scenes
                todo += [alias.name for alias in node.names]                 # read them too
    return out                                                               # every source


def private_markers():
    """This machine's private markers and their scan (`tools/rewrite.py`, which the private check uses), or None
    where that file is absent (the public tree holds neither)."""
    path = REPO / "tools" / "rewrite.py"                                     # private, never exported
    if not path.is_file():                                                   # the public tree
        return None                                                          # the path rule alone
    sys.path.insert(0, str(path.parent))                                     # its own imports
    spec = importlib.util.spec_from_file_location("haides_rewrite", path)    # by its path
    module = importlib.util.module_from_spec(spec)                           # loaded
    spec.loader.exec_module(module)                                          # its functions defined
    return module.find_personal, module.personal_markers(None)               # the scan and its markers


def test_nothing_the_frames_type_or_show_holds_a_real_path_or_a_private_detail():
    # Catches: a frame typing or a scene drawing a real home folder, a real name or address, so that a picture made
    # from it would publish it.
    texts = {"typed": "\n".join(frames.typed()), **scene_sources({s for f in frames.FRAMES for s in f.scenes})}
    assert [k for k, text in texts.items() if REAL_HOME.search(text)] == []  # only the fakes' /home/user
    private = private_markers()                                              # the machine's own, where present
    if private is not None:                                                  # the private tree
        find, markers = private                                              # the scan
        assert [(k, find(text, markers)) for k, text in texts.items() if find(text, markers)] == []
