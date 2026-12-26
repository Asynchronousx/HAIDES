"""How high a sign is drawn at zoom 100, by the place it stands in (style.css, «The bars of the window»): written once,
for every test that measures one. In a bar, whose words are 13 px (the labels 14), 12; in the key menu, whose words are 13, 12; in a list
or a panel 16. Cerberus alone is wider than high.
"""
SIDE = {"bar": 12, "keys": 12, "list": 16}                                   # a place → a sign's height, px
BAR = SIDE["bar"]                                                            # a bar's sign
WIDE = int(BAR * 1.7)                                                        # Cerberus' width there: 20 at 12 px (lead.css: 1.7 times, down)
LEAD_BOX = max(24, WIDE)                                                     # his control's box: 24 at least, as every other one
PLACE = """((s) => s.closest('#tabs, #topbar, .section-head, .file-head') ? 'bar' : s.closest('#keymenu') ? 'keys' : 'list')"""


def box(name: str, place: str) -> "list[int]":
    """The width and the height of a sign's box: 1.7 times as wide as high for the three heads, in whole pixels."""
    side = SIDE[place]                                                       # its height
    return [int(side * 1.7) if name == "lead" else side, side]
