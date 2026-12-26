"""What stands in a port's place on a host that has no half for it yet: the contract itself, the calls it cannot answer
there refused by name. The sentence and its error are one for every host (`macos/refusal`): «not available on this
system: <what>».

`missing` makes it from the first host's class or function, so its names, its signatures and its kinds (a coroutine
stays one) are the contract's, and a caller that already says a failure of that port in words says this one the same way.
"""
from __future__ import annotations

import functools                                                             # the contract's name, signature and words
import inspect                                                               # whether a call is awaited
from typing import Any, Callable                                             # a class or a function; its refusal

from ade.adapters.macos.refusal import Refused, refused                      # the one sentence, and its error


def missing(first: Any, what: str, methods: tuple[str, ...] = (), says: Callable[[str], object] = Refused) -> Any:
    """`first` with `what` refused: a class derived from the class `first` whose `methods` refuse, or, with no method, a
    function like the function `first`. `says` makes, from the sentence, the error each raises or, when it makes none,
    the answer each gives."""
    why = refused(what)                                                      # the one sentence
    if not methods:                                                          # a function
        return _refusing(first, says, why)                                   # refuses when called
    return type(first.__name__, (first,), {name: _refusing(getattr(first, name), says, why) for name in methods})


def _refusing(call: Callable, says: Callable[[str], object], why: str) -> Callable:
    """`call`'s name, signature and kind, with the refusal in place of its work."""
    def answered() -> object:
        """The error raised, or the answer given; made anew at each call."""
        said = says(why)                                                     # an error, or what a caller reads
        if isinstance(said, BaseException):                                  # an error
            raise said                                                       # as that port raises its own
        return said                                                          # an answer

    @functools.wraps(call)
    async def awaited(*_args: object, **_kwargs: object) -> object:
        """A coroutine's refusal."""
        return answered()                                                    # when awaited

    @functools.wraps(call)
    def plain(*_args: object, **_kwargs: object) -> object:
        """A plain call's refusal."""
        return answered()                                                    # at once
    return awaited if inspect.iscoroutinefunction(call) else plain           # as the contract's
