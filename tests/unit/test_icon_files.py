"""The icon files of the native builds (`packaging/icon_files.py`): every picture in them is the approved set's own,
pixel by pixel, at every size a system asks for. The file is read back here by its published layout.
"""
import struct                                                                # an icon file's headers

from tests.unit.native_scripts import PACKAGING, icon_files                  # the maker
from tests.unit.test_release_icons import png_size                           # a PNG's own header

ICONS = PACKAGING / "icons"                                                  # the approved set
SIDES = (16, 24, 32, 48, 64, 128, 256)                                       # written out


def entries(data: bytes) -> "list[tuple[int, bytes]]":
    """An icon file's pictures: (side, bytes), by its header and its entries."""
    reserved, kind, count = struct.unpack_from("<HHH", data)                 # its header
    assert (reserved, kind) == (0, 1)                                        # an icon, not a pointer
    rows = [struct.unpack_from("<BBBBHHII", data, 6 + 16 * n) for n in range(count)]  # an entry a picture
    assert all(row[0] == row[1] and row[4:6] == (1, 32) for row in rows)     # square, 32 bits a pixel
    return [(row[0] or 256, data[row[7]:row[7] + row[6]]) for row in rows]   # 0 is written for 256


def test_a_programs_icon_holds_the_sets_own_pictures():
    # Catches: a size drawn again or scaled (the hand-drawn 16, 24 and 32 lost), a row turned over, a mask that hides.
    found = entries(icon_files.ico([icon_files.picture(ICONS, side) for side in SIDES]))  # made, read back
    assert [side for side, _data in found] == list(SIDES)                    # every size, in order
    assert found[-1][1] == (ICONS / "set" / "256x256.png").read_bytes()      # the largest is the PNG itself
    for side, data in found[:-1]:                                            # each bitmap
        size, width, height, planes, bits = struct.unpack_from("<IiiHH", data)  # its header
        assert (size, width, height, planes, bits) == (40, side, side * 2, 1, 32), side  # the colours, the mask
        _side, rows = icon_files.pixels((ICONS / "set" / f"{side}x{side}.png").read_bytes())  # as approved
        line, mask = side * 4, (side + 31) // 32 * 4                         # a row of each, in bytes
        for y, row in enumerate(rows):                                       # from the top
            at = 40 + (side - 1 - y) * line                                  # the file goes from the bottom
            shown = data[at:at + line]                                       # blue, green, red, alpha
            assert bytes(shown[i + j] for i in range(0, line, 4) for j in (2, 1, 0, 3)) == row, (side, y)  # the same
            under = data[40 + side * line + (side - 1 - y) * mask:][:mask]   # its row of the mask
            hidden = [bool(under[x // 8] & 0x80 >> x % 8) for x in range(side)]  # a bit a pixel
            assert hidden == [row[x * 4 + 3] == 0 for x in range(side)], (side, y)  # hidden exactly where not seen


def test_the_sets_pictures_under_the_names_its_maker_wants(tmp_path):
    # Catches: a picture of another size under a name (`iconutil` refuses the folder), or the largest one scaled up.
    folder = icon_files.iconset(ICONS, tmp_path / "icon.iconset")            # made
    names = {path.name: png_size(path) for path in folder.iterdir()}         # each file's own size
    assert names == {name: (side, side) for name, side in {                  # written out
        "icon_16x16.png": 16, "icon_16x16@2x.png": 32, "icon_32x32.png": 32, "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128, "icon_128x128@2x.png": 256, "icon_256x256.png": 256, "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512, "icon_512x512@2x.png": 1024}.items()}
    assert (folder / "icon_16x16.png").read_bytes() == (ICONS / "set" / "16x16.png").read_bytes()  # the set's own
