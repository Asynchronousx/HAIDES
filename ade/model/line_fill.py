"""A line of a described CLI with its places filled, each value written as the argument it stands in wants it: inside an
object or a list of JSON as JSON writes a text, behind the `?` of an address as an address writes it, elsewhere as it
is. So a folder with a quote, a backslash, a blank or an `&` in its name stays that folder. Pure.
"""
from __future__ import annotations

import json                                                                  # a text inside JSON
import re                                                                    # an address
from typing import Iterable, Mapping                                         # a line; the values
from urllib.parse import quote                                               # a text inside an address

from ade.model.cli_table import PLACE, DescriptionError                      # `{folder}`; what refuses a file

ADDRESS = re.compile(r"/[^\s{}?]*\?.*")                                      # `/api/config?folder={folder}`
_TRY = 'a "quoted\\ name'                                                    # what would end a text of JSON early


def filled_in(line: Iterable[str], values: Mapping[str, str]) -> tuple[str, ...]:
    """The arguments with their places filled, in one pass over the file's own words; each stays one argument."""
    in_json = {name: json.dumps(value)[1:-1] for name, value in values.items()}  # without the quotes around it
    in_address = {name: quote(value, safe="", errors="surrogateescape") for name, value in values.items()}

    def one(argument: str) -> str:
        """This argument, whole."""
        of = in_json if is_json(argument) else in_address if ADDRESS.fullmatch(argument) else values
        return PLACE.sub(lambda place: of.get(place[1], place[0]), argument)
    return tuple(one(argument) for argument in line)


def is_json(argument: str) -> bool:
    """Whether an argument is an object or a list of JSON."""
    try:
        return isinstance(json.loads(argument), (dict, list))
    except (ValueError, RecursionError):                                     # a plain word
        return False


def check_places(key: str, line: tuple[str, ...], allowed: Iterable[str]) -> set[str]:
    """The places that a line of a file holds, as often as it likes. `DescriptionError` for one that has no meaning
    there, and for an argument of JSON that is none, or that has a place outside a text."""
    names = tuple(allowed)
    held = {place for one in line for place in PLACE.findall(one)}
    for place in sorted(held - set(names)):                                  # a slip, or one of another line
        raise DescriptionError(key, f"holds {{{place}}}, which has no meaning there")
    for one, tried in zip(line, filled_in(line, dict.fromkeys(names, _TRY))):
        if one[0] in "[{" and not PLACE.match(one) and not (is_json(one) and is_json(tried)):
            raise DescriptionError(key, "holds an argument of JSON that is none, or a place in it outside a text")
    return held
