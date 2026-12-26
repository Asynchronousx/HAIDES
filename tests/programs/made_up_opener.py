#!/usr/bin/env python3
"""A made-up coding CLI whose sessions are made before they are opened, for `usecases/held_models` and as an example of
a file with `read = "table"`, `before` and `[models.set]` (`opener.toml` beside it):

    opener models                                a table for people: provider, model, context, thinking
    opener has FOLDER                            the models it has there now, as JSON: none at its first look
    opener make JSON                             a session with a model: id, model, provider, effort, folder
    opener --session ID [--prompt=TEXT]          a view: it draws the model the session has, `usual` for one never made

Its folder is `OPENER_HOME`: a session is `made/<id>.json`, what is set is `settings.json`, and `asked.jsonl` has a line
for each prompt, with the model it went to. `lists.txt` there is printed in the place of its table; with a file `fails`
its lines `models` and `make` fail with what stands in it.
"""
import json
import os
import sys
import tty
from pathlib import Path

HOME = Path(os.environ["OPENER_HOME"])
TABLE = """provider  model     context  thinking
one       small     128K     no
one       deep/one  128K     yes
two       small     32K      no
"""


def say(text: str) -> None:
    """Drawn, or told to the terminal."""
    os.write(1, text.encode())


def view(id: str, prompt: str) -> int:
    """One session, until its terminal goes; it is at rest whenever it is not asked."""
    made = HOME / "made" / f"{id}.json"
    has = json.loads(made.read_text(encoding="utf-8")) if made.exists() else {"model": "usual"}
    tty.setraw(0)
    say(f"\x1b[2J\x1b[H{has['model']} in {os.getcwd()}\r\n\x1b]7501;state=idle\x07")
    if prompt:
        with (HOME / "asked.jsonl").open("a", encoding="utf-8") as asked:
            asked.write(json.dumps({**has, "prompt": prompt}) + "\n")
        say(f"\x1b]7501;state=working\x07{prompt}\r\n\x1b]7501;state=done\x07")
    while os.read(0, 1024):
        pass
    return 0


def main(words: "list[str]") -> int:
    """One line of it."""
    if words[:1] in (["models"], ["make"]) and (HOME / "fails").exists():
        print((HOME / "fails").read_text(encoding="utf-8"), file=sys.stderr)
        return 3
    if words[:1] == ["models"]:
        print((HOME / "lists.txt").read_text(encoding="utf-8") if (HOME / "lists.txt").exists() else TABLE, end="")
    elif words[:1] == ["has"]:
        seen = HOME / "seen.txt"
        before = seen.read_text(encoding="utf-8").splitlines() if seen.exists() else []
        seen.write_text("\n".join([*before, words[1]]), encoding="utf-8")
        late = [{"provider": "two", "id": one} for one in ("small", "own/tuned")]
        own = [{"provider": "one", "id": one} for one in ("small", "deep/one")]
        print(json.dumps({"data": [[], own, own + late][min(before.count(words[1]), 2)]}))
    elif words[:1] == ["make"]:
        what = json.loads(words[1])
        (HOME / "made").mkdir(parents=True, exist_ok=True)
        (HOME / "made" / f"{what['id']}.json").write_text(json.dumps(what), encoding="utf-8")
    else:
        return view(words[words.index("--session") + 1],
                    next((word.partition("=")[2] for word in words if word.startswith("--prompt=")), ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
