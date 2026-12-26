"""The vendored terminal widget is the reviewed one: its files have the digests of `VENDOR.md` (the WebGL
addon and its licence included), and what it sends of its own accord is known."""
import hashlib                                                               # sha256
import re                                                                    # where the widget sends something
from pathlib import Path                                                     # the files

VENDOR = Path(__file__).resolve().parents[2] / "ade" / "web" / "vendor"      # xterm 6.0.0, fit 0.11.0, WebGL 0.19.0
DIGESTS = {                                                                  # file → sha256, as `VENDOR.md` records them
    "xterm.mjs": "b336ec65a086c056d4804b3d4c2347da5663d3f23c3f25be866467bd8857ad59",
    "xterm.css": "854a7c0fb70e8b1a083c16797ab827299fb18744f5ad34f227b48337e33293c6",
    "addon-fit.mjs": "2d87e1bddc73be9111de8beee5370c3bb7aac9c94e18e6f245f02ca741ef1769",
    "LICENSE-xterm": "b569f629d00f2626a8100df2a1798210535621e42164dfd426a6fe5aac7b0ccd",
    "LICENSE-addon-fit": "e256f01188af527e4d06d21d06fbf785ae9c50d4b328bf03cbe0ba7f0aa4228f",
    "addon-webgl.mjs": "5ac2cbbb8a861ba99176eda0ee91f10c08de32d091e3488edf699ad111131ebb",  # as `VENDOR.md` records it
    "LICENSE-addon-webgl": "21b975c39532001d431dc3b2c29fbff691d83f370833a66b54698bda290fde0e",
}


def test_vendored_files_match_their_checksums():
    """Every kept file hashes to its recorded digest, and the record beside them names the same digests."""
    record = (VENDOR / "VENDOR.md").read_text(encoding="utf-8")              # the record carried with the files
    for name, digest in DIGESTS.items():                                     # each kept file
        assert hashlib.sha256((VENDOR / name).read_bytes()).hexdigest() == digest, name  # byte for byte
        assert digest in record, name                                        # and the record says the same
    assert sorted(p.name for p in VENDOR.iterdir()) == sorted([*DIGESTS, "VENDOR.md"])  # nothing else is vendored


ANSWERS = {                                                                  # sent by the widget with no key pressed →
                                                                             # who asked for it, in `terminal_replies.js`
    'b.ESC+"[?1;2c"': "CSI c", 'b.ESC+"[?6c"': "CSI c", 'b.ESC+"[>0;276;0c"': "CSI > c",
    'b.ESC+"[>85;95;0c"': "CSI > c", 'e.params[0]+"c"': "CSI > c", 'b.ESC+"[>83;40003;0c"': "CSI > c",
    '`${b.ESC}[${i?"":"?"}${A};${R}$y`': "CSI $ p", "`${b.ESC}[0n`": "CSI n", "`${b.ESC}[${i};${r}R`": "CSI n",
    "`${b.ESC}[?${i};${r}R`": "CSI ? n", "`${b.ESC}${a}${b.ESC}\\\\`": "DCS $ q",
    "`${b.ESC}]${n};${ml(o)}${fs.ST}`": "OSC 4, 10, 11, 12"}
NOT_ASKED = {                                                                # nobody has to silence these
    "`${b.ESC}[8;${this._bufferService.rows};${this._bufferService.cols}t`",  # sizes: only for a page that sets
    "`${b.ESC}[4;${r};${i}t`", "`${b.ESC}[6;${o};${n}t`",                    # `windowOptions`: ours does not
    'b.ESC+"[I"', 'b.ESC+"[O"',                                              # the focus: the person's own
    "e,i"}                                                                   # `Terminal.input`: whoever calls it says


def test_every_answer_the_widget_gives_of_itself_is_known():
    """What it sends without the mark of a person's key is one of these: an answer that `terminal_replies.js` silences,
    or none. A newer widget that answers one more question fails here, not in a program that reads the answer as keys."""
    text = (VENDOR / "xterm.mjs").read_text(encoding="utf-8")
    calls = [text[found.end():] for found in re.finditer(r"\.triggerDataEvent\(", text)]
    sent = {call[:length] for call in calls for length in [_length(call)] if not call[:length].endswith(",!0")}
    assert sent == set(ANSWERS) | NOT_ASKED and len(calls) == 32
    page = VENDOR.parent / "js"
    assert not [file.name for file in page.glob("*.js") if "windowOptions" in file.read_text(encoding="utf-8")]


def _length(call: str) -> int:
    """How long the argument of a call is, up to the bracket that closes it: none stands alone in a text."""
    depth = 1                                                                # inside the call
    for place, sign in enumerate(call):
        depth += {"(": 1, ")": -1}.get(sign, 0)
        if depth == 0:                                                       # its own
            return place
    raise AssertionError("a call without an end")
