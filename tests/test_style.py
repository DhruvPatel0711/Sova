"""Every colour in light and dark can be read, in the SOVA window and on the pill's glass over any desktop."""
import re
from pathlib import Path

import pytest

from sova.window.program import COLOURS

CSS = (Path(__file__).parent.parent / "showcase/app/src/sova/palettes.css").read_text(encoding="utf-8")
PAIRS = [("ink", ("page", "card", "soft"), 7), ("quiet", ("page", "card", "soft"), 4.5), ("ink", ("tint",), 4.5), ("accent", ("card", "page", "tint"), 4.5), ("on-fill", ("fill",), 4.5), ("edge", ("page", "card"), 3)]


def block(selector):
    line = next(line for line in CSS.splitlines() if line.startswith(selector + " {"))
    return {n: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for n, h in re.findall(r"--c-([\w-]+): #(\w{6})", line)}


def contrast(a, b):
    light = lambda c: sum(w * (v / 255 / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4) for w, v in zip((0.2126, 0.7152, 0.0722), c))
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def failures(c, dark):
    bad = [f"{front} on {back}" for front, backs, least in PAIRS for back in backs if contrast(c[front], c[back]) < least]
    # The pill is 80% grey glass. Behind it can be pure black or pure white. The accent draws its voice mark and focus ring.
    for behind in (0, 255):
        if contrast(c["accent"], (round(0.8 * (20 if dark else 250) + 0.2 * behind),) * 3) < 3:
            bad.append(f"accent on glass over {behind}")
    return bad


@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("colour", COLOURS)
def test_a_colour_can_be_read(colour, dark):
    grey = colour == "grey"
    assert failures(block((".dark" if dark else ":root" if grey else "") + ("" if grey else f"[data-colour={colour}]")), dark) == []


def test_control_a_grey_that_is_too_pale_is_caught():
    assert "quiet on card" in failures(block(":root") | {"quiet": (0x99,) * 3}, False)
