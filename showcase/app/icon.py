"""Draws sova/window/sova.ico from the logo in src/sova/eyes.tsx. Run from the project folder: `uv run --with pillow python showcase/app/icon.py`."""
from pathlib import Path

from PIL import Image, ImageDraw

SIZES = 16, 20, 24, 32, 40, 48, 64, 128, 256
INK, PAPER, GLASS = (22, 22, 22, 255), (255, 255, 255, 255), (14, 165, 233, 255)


def draw(size):
    k = 2048 / 64  # drawn large, then made smaller, for smooth edges
    small = size < 40
    image = Image.new("RGBA", (2048, 2048))
    pen = ImageDraw.Draw(image)
    box = lambda x, y, w, h: [round(v * k) for v in (x, y, x + w, y + h)]
    pen.rounded_rectangle(box(0, 0, 64, 64), 16 * k, fill=INK)
    # Fine lines vanish in small icons, so there the line and the pupils are heavier and the eyes stand further apart.
    line, pupil, scale, wide, lefts = (5, 5.5, 0.9, 22.5, (3, 38.5)) if small else (3.6, 4.6, 0.82, 25.5, (3.5, 35))
    glass = tuple(round(a * 0.35 + b * 0.65) for a, b in zip(GLASS, INK))
    at = lambda v: 32 + (v - 32) * scale
    for left in lefts:
        x, y, w, h = at(left), at(15), wide * scale, 34 * scale
        o = line * scale / 2
        pen.rounded_rectangle(box(x - o, y - o, w + 2 * o, h + 2 * o), (11 * scale + o) * k, fill=PAPER)
        pen.rounded_rectangle(box(x + o, y + o, w - 2 * o, h - 2 * o), (11 * scale - o) * k, fill=glass)
        cx, cy, r = at(left + wide * 2 / 3), at(38 if not small else 37), pupil * scale
        pen.ellipse(box(cx - r, cy - r, 2 * r, 2 * r), fill=PAPER)
    return image.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    images = [draw(s) for s in SIZES]
    images[-1].save(Path(__file__).parents[2] / "sova/window/sova.ico", sizes=[(s, s) for s in SIZES], append_images=images[:-1])
