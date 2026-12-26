"""A Markdown file as pieces: `model.markdown`'s own. Pure."""
from __future__ import annotations

from ade.model.markdown import parse                                         # the parser
from ade.model.views.shape import Made, Source                               # what is given and made


def make(source: Source) -> Made:
    """The file's blocks, each with the line it starts on. Any text is a document."""
    document = parse(source.text, source.path)                               # never raises
    return Made(blocks=document["blocks"], lines=document["lines"], more=document["cut"])  # as the page draws them
