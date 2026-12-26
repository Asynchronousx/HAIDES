"""One conversation under two accounts, with no disk: each account's texts are lists of lines; two accounts that share
one hold the very same list. What a session rests with is a `Stood` a test can set.
"""
from __future__ import annotations

from ade.adapters.source_port import SameConversation                        # what is faked
from ade.model.command_line import CommandLine                               # a line
from ade.model.row import Row                                                # a session
from ade.model.same_conversation import Goes, Stood, goes_on                 # the rules
from ade.model.source import Resume                                          # where, and under which name

TEXTS: dict[str, tuple["FakeSame", str]] = {}                                # a file's path → whose, and which


class FakeSame:
    """`texts` maps a conversation to its lines; `kept` a row's key to what it is woken with; `links` False: a volume
    where a text is copied; `parts` True: this account puts what it is given aside and begins anew."""
    ADAPTER = SameConversation                                               # checked against it

    def __init__(self, id: str):
        """Nothing of any conversation."""
        self.id, self.texts, self.kept = id, {}, {}                          # its name; its texts; its rows' options
        self.stands: dict[str, Stood] = {}                                   # a conversation → how it stands at its end
        self.links, self.parts, self.done = True, False, []                  # its volume; its temper; what was asked
        self.gone: str | None = None                                         # why its disk refuses, if it does

    def path(self, conversation: str) -> str:
        """Where the text would stand."""
        TEXTS[path := f"/{self.id}/{conversation}.jsonl"] = (self, conversation)
        return path

    async def file(self, conversation: str) -> str | None:
        """Its path, once there is one."""
        return self.path(conversation) if conversation in self.texts else None

    async def shares(self, file: str) -> bool:
        """One text, or one that holds the other."""
        whose, talk = TEXTS[file]
        return talk in self.texts and self._goes(whose, talk) is not Goes.NEITHER

    async def holds(self, file: str) -> bool:
        """Line by line."""
        whose, talk = TEXTS[file]
        lines = whose.texts[talk]
        return self.texts.get(talk, [])[:len(lines)] == lines

    async def fits(self, file: str) -> None:
        """Refused where neither holds the other."""
        whose, talk = TEXTS[file]
        if self._goes(whose, talk) is Goes.NEITHER:
            raise ValueError("two versions")

    async def take(self, file: str, folder: str) -> None:
        """The two are one, or alike."""
        await self.fits(file)
        if self.gone is not None:
            raise OSError(28, self.gone)
        whose, talk = TEXTS[file]
        text = self.texts[talk] if self._goes(whose, talk) is Goes.THERE else whose.texts[talk]
        whose.texts[talk] = text
        self.texts[talk] = text if self.links else list(text)
        self.done.append(("take", talk, folder))

    async def whole(self, conversation: str) -> bool:
        """Unless this account parts them."""
        self.done.append(("whole", conversation))
        return not self.parts

    async def helped(self, conversation: str) -> int:
        """Counted as asked."""
        self.done.append(("helped", conversation))
        return 0

    async def drop_aside(self, conversation: str) -> int:
        """Counted as asked."""
        self.done.append(("drop_aside", conversation))
        return 0

    async def stood(self, row: Row, file: str | None = None) -> Stood:
        """What a test wrote, in the row's folder."""
        default = Stood("default", None, None, row.cwd)
        return self.kept.get(row.key, default) if file is None else self.stands.get(row.session_id, default)

    def first_line(self, resume: Resume, stood: Stood) -> CommandLine:
        """`made-up go <id> <mode>`."""
        return CommandLine(("made-up", "go", resume.conversation, str(stood.mode)), resume.folder)

    def copy_line(self, resume: Resume, file: str, stood: Stood) -> CommandLine:
        """`made-up carry <file> <mode> <its options>`."""
        return CommandLine(("made-up", "carry", file, str(stood.mode), *(one[0] for one in stood.more)), resume.folder)

    def unlike(self, now: Stood, kept: Stood) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """`--less` restricts, any other allows more."""
        wider = [one[0] for one in now.more if one not in kept.more and one[0] == "--less"]
        return tuple(wider), tuple(one[0] for one in now.more if one not in kept.more and one[0] != "--less")

    def wake_line(self, row: Row) -> CommandLine:
        """`made-up go <id>`."""
        return CommandLine(("made-up", "go", row.session_id), row.cwd)

    def _goes(self, whose: "FakeSame", talk: str) -> Goes:
        """By what the two hold."""
        here, there = whose.texts[talk], self.texts.get(talk)
        if there is None or there is here:
            return Goes.ONE
        return goes_on(False, here[:len(there)] == there, there[:len(here)] == here)
