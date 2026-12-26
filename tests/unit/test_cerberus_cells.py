"""The sign of the session that leads the others, as text (`ade/web/js/cerberus_cells.js`): one drawing at each size."""
import re                                                                    # the rows of the table
from pathlib import Path                                                     # the page's files

PAGE = Path(__file__).resolve().parents[2] / "ade" / "web"                   # the page's folder
SIZES = [re.findall(r'"([^"]+)"', one) for one in
         (PAGE / "js" / "cerberus_cells.js").read_text(encoding="utf-8").split("  [ //")[1:]]  # finest first
BOXES = (16, 18, 20, 22, 24, 25, 27, 30, 32, 33, 36, 40, 44)                 # a sign's height, in the screen's pixels


def test_each_size_is_whole_and_symmetric():
    # Catches: a row cut short, a letter that no sheet colours, a head turned, a size out of order.
    assert len(SIZES) == 7 and [len(one) for one in SIZES] == sorted((len(one) for one in SIZES), reverse=True)
    for rows in SIZES:
        assert {len(row) for row in rows} == {len(rows[0])} and set("".join(rows)) == set(".#sleb"), len(rows)
        assert [row[::-1] for row in rows] == rows, len(rows)                # the left head is the right one


def test_each_box_holds_one_and_has_one_a_little_larger():
    """Under the pointer he grows, at every zoom and on every screen (`js/cells` `sizesFor`: 1.3 times at most)."""
    # Catches: a size taken out, after which he stands small in his box or does not grow; one wider than his box.
    share = float(re.search(r"var\(--icon\)\) \* ([\d.]+)", (PAGE / "lead.css").read_text(encoding="utf-8"))[1])
    for box in BOXES:
        wide = int(box * share)                                              # as lead.css rounds it
        fit = [(len(r[0]) * by, len(r) * by) for r in SIZES for by in range(1, 5) if len(r[0]) * by <= wide and len(r) * by <= box]
        best = max(fit)
        assert best[1] >= 0.85 * box, (box, best)
        assert any(1 < len(r[0]) * by / best[0] <= 1.3 for r in SIZES for by in range(1, 7)), box
