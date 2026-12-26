"""A text on the client's standard input (`cli/ade`): read to its end, never taken from the line a shell has changed;
and an answer that is words alone printed as it stands."""
import asyncio                                                               # the in-process server
import io                                                                    # an input with no file behind it
import json                                                                  # an answer
import os                                                                    # a pipe
import sys                                                                   # the client's own input

import pytest                                                                # each case

from ade.cli import ade as cli                                               # under test
from ade.model.command import Arg, Kind, Spec                                # a command that takes one
from tests.cli.test_ade import with_backend                                  # the page and the endpoint, one port

SPEC = Spec("made-up-text", Kind.OPEN, (Arg("session", "str"), Arg("text", "text", False)), "made up")  # as an order's


def ran(tmp_path, *lines):
    """The exit codes of these lines, and what the handler got: its text is said back as words."""
    got = []

    def run(env, control, backend):
        async def handler(args, caller):
            got.append(dict(args))
            return {"text": f"{args['session']}\n«{args.get('text')}»"}
        backend.table.register(SPEC, handler)
        return [cli.main(list(line), env, control) for line in lines]
    return asyncio.run(with_backend(tmp_path, run)), got


def test_the_page_before_a_first_answer_is_printed_though_the_client_asks_twice(tmp_path, monkeypatch, capsys):
    """The client asks for the table before it sends a command with arguments: the page comes with that answer."""
    # Catches: a page that the client's own question uses up, so that the session never reads what it can do.
    pages = ["You lead\n«è»"]
    leading = type("Leading", (), {"is_lead": lambda *_: False, "first_page": lambda *_: pages.pop() if pages else None})()

    def run(env, control, backend):
        backend.table.use_leading(leading)
        return [cli.main(list(line), env, control) for line in (("diff", "nobody"), ("diff", "nobody"))]
    assert asyncio.run(with_backend(tmp_path, run)) == [cli.EXIT_REFUSED] * 2
    page, refusal = capsys.readouterr().out.split("{", 1)
    assert page == "You lead\n«è»\n" and refusal.count('"ok": false') == 2  # once, then the two answers
    pages.append("again")
    asyncio.run(with_backend(tmp_path, lambda env, control, backend: (
        backend.table.use_leading(leading), cli.main(["commands"], env, control))[1]))  # a line with no argument
    assert capsys.readouterr().out.startswith("again\n{")


def given(monkeypatch, data: bytes, end: bool = True):
    """`data` on this process's standard input, a pipe that is closed after it unless `end` is false."""
    reading, writing = os.pipe()
    os.write(writing, data)
    if end:
        os.close(writing)
    monkeypatch.setattr(sys, "stdin", os.fdopen(reading))


def test_the_text_is_read_to_its_end_and_an_answer_of_words_is_printed_as_it_stands(tmp_path, monkeypatch, capsys):
    """New lines, quotes and signs that a shell would read stay what they are."""
    # Catches: a text cut at its first line; one passed through a shell's own reading; words printed as JSON.
    text = "one `two` $(three) \"four\" 'five'\n\ttabbed · è\n"
    given(monkeypatch, text.encode())
    codes, got = ran(tmp_path, ("made-up-text", "00000001"))
    assert codes == [cli.EXIT_OK] and got == [{"session": "00000001", "text": text}]
    assert capsys.readouterr().out == f"00000001\n«{text}»\n"


@pytest.mark.parametrize("line", [("made-up-text", "a", "--text", "x"), ("made-up-text", "a", "x")])
def test_a_text_on_the_line_is_refused(tmp_path, monkeypatch, capsys, line):
    """Nothing is sent: what stands there is what a shell made of it. The answer names the way that works."""
    # Catches: «too many arguments», after which an agent tries the same line with other quotes.
    given(monkeypatch, b"")
    codes, got = ran(tmp_path, line)
    said = json.loads(capsys.readouterr().out)
    assert codes == [cli.EXIT_REFUSED] and got == [] and said["ok"] is False
    assert "give the text on standard input or with --file <path>" in said["error"], said


def test_a_terminal_gives_none_and_a_pipe_that_never_ends_is_said(tmp_path, monkeypatch, capsys):
    """The client neither waits for a person to type nor for a pipe that a CLI leaves open."""
    monkeypatch.setattr(cli, "STDIN_WAIT_S", 0.2)
    monkeypatch.setattr(sys, "stdin", type("Terminal", (io.StringIO,), {"isatty": lambda self: True})())
    codes, got = ran(tmp_path, ("made-up-text", "a"))
    assert codes == [cli.EXIT_OK] and got == [{"session": "a", "text": ""}] and capsys.readouterr().out
    given(monkeypatch, b"half", end=False)
    codes, got = ran(tmp_path, ("made-up-text", "a"))
    assert codes == [cli.EXIT_REFUSED] and got == []
    assert "did not end within" in json.loads(capsys.readouterr().out)["error"]


def test_a_text_without_end_is_refused_by_its_length(tmp_path, monkeypatch, capsys):
    """Before it is sent anywhere."""
    monkeypatch.setattr(cli, "STDIN_MAX", 10)
    given(monkeypatch, b"x" * 11)
    codes, got = ran(tmp_path, ("made-up-text", "a"))
    assert codes == [cli.EXIT_REFUSED] and got == [] and "more than 10 bytes" in capsys.readouterr().out


@pytest.mark.parametrize("mark", [b"", b"\xef\xbb\xbf"])
def test_the_text_of_a_file(tmp_path, monkeypatch, capsys, mark):
    """In UTF-8, with or without its mark; standard input is not touched, and the path is no argument of the command."""
    # Catches: Windows' shells, which have no `<<`; a mark that becomes the first letter of an order.
    monkeypatch.setattr(sys, "stdin", None)
    file = tmp_path / "an order.txt"
    file.write_bytes(mark + "one\n«two» è\n".encode())
    codes, got = ran(tmp_path, ("made-up-text", "a", "--file", str(file)), ("made-up-text", f"--file={file}", "a"))
    assert codes == [cli.EXIT_OK] * 2 and got == [{"session": "a", "text": "one\n«two» è\n"}] * 2
    assert capsys.readouterr().out


@pytest.mark.parametrize("data", ["è".encode("cp1252"), "an order".encode("utf-16"), "an order".encode("utf-16-le")])
def test_what_is_not_utf_8_is_refused_whole(tmp_path, monkeypatch, capsys, data):
    """On standard input and in a file; the refusal names the way that works."""
    # Catches: an order given with signs in the place of its letters.
    (tmp_path / "old.txt").write_bytes(data)
    given(monkeypatch, data)
    codes, got = ran(tmp_path, ("made-up-text", "a"), ("made-up-text", "a", "--file", str(tmp_path / "old.txt")))
    said = capsys.readouterr().out
    assert codes == [cli.EXIT_REFUSED] * 2 and got == [] and said.count("--file <path>") == 2 == said.count("is not UTF-8")


@pytest.mark.parametrize("line, why", [(("--file",), "needs a path"), (("--file", "nowhere.txt"), "nowhere.txt cannot be read"),
                                       (("--file", "."), "cannot be read")])
def test_a_file_that_is_not_there_is_said(tmp_path, monkeypatch, capsys, line, why):
    """Nothing is sent."""
    # Catches: an empty order in the place of a wrong path.
    monkeypatch.setattr(sys, "stdin", None)
    codes, got = ran(tmp_path, ("made-up-text", "a", *line))
    assert codes == [cli.EXIT_REFUSED] and got == [] and why in capsys.readouterr().out
