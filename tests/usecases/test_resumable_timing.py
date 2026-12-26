"""The time of one opening of the new-session panel's past conversations, measured over a made-up config folder of
2,000 transcripts under `tmp_path` (the real reader, the real disk; nothing outside `tmp_path` is read). Kept out of
the fast suite (`timing`): the time is reported, never a gate; the listing's result is.

    .venv/bin/python -m pytest -q -s -m timing tests/usecases/test_resumable_timing.py
"""
import asyncio                                                               # the use case is async
import json                                                                  # transcript lines
import os                                                                    # file times
import time                                                                  # the measure

import pytest                                                                # the marker

from ade.adapters.claude.transcript_reader import TranscriptReader           # the real reader
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.resumable import RESUMABLE_READ_MAX                           # the bound
from ade.usecases.resumable import listing                                   # under measure
from tests.usecases.history_rig import history                               # Claude Code's history over the reader

pytestmark = pytest.mark.timing                                              # outside the verifier
FILES, FOLDERS = 2000, 40                                                    # transcripts; project folders
HOMES = ("/home/user", "/var/home/user")                                     # the home, both spellings
PAD = "made-up words of a long first answer " * 200                          # about 7 KB of a second line


def made_up_config(root) -> None:
    """2,000 transcripts in 40 project folders, each a prompt in its folder then a long answer, one second apart;
    the chosen folder's are one in fifty, spread from the newest to the oldest."""
    for n in range(FILES):                                                   # oldest first
        folder = "/home/user/garden" if n % 50 == 0 else f"/home/user/p{n % FOLDERS}"  # one in fifty is the garden's
        path = root / "projects" / f"-home-user-p{n % FOLDERS}" / f"00000000-0000-4000-8000-{n:012x}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)                       # its project folder
        lines = [{"type": "user", "cwd": folder, "message": {"role": "user", "content": f"made-up question {n}"}},
                 {"type": "assistant", "cwd": folder, "message": {"role": "assistant",
                                                                  "content": [{"type": "text", "text": PAD}]}}]
        path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")  # two lines
        os.utime(path, (1_700_000_000 + n, 1_700_000_000 + n))               # a made-up, increasing time


def test_one_opening_over_two_thousand_transcripts(tmp_path):
    # Catches: an opening that reads past the bound, or lists another folder's; the time is printed for the report.
    made_up_config(tmp_path / "config")                                      # the made-up config folder
    reader = TranscriptReader(Env({"HOME": str(tmp_path), "CLAUDE_CONFIG_DIR": str(tmp_path / "config")}))
    started = time.perf_counter()                                            # the opening's start
    answer = asyncio.run(listing(history(reader), ("/var/home/user/garden",), HOMES, {}, set(), 1_700_003_000.0))
    took = time.perf_counter() - started                                     # one opening, seconds
    print(f"\none opening over {FILES} transcripts (bound {RESUMABLE_READ_MAX}): {took * 1000:.0f} ms, "
          f"{len(answer['rows'])} rows, note «{answer['note']}»")             # reported, never gated
    assert len(answer["rows"]) == 10 and answer["note"] == "1500 older files not searched"  # 500 read: ten of them
    assert answer["rows"][0]["prompt"] == "made-up question 1950"            # the newest of the garden's first
