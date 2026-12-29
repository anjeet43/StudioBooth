"""Render the six supplied strip designs with captured photos under their artwork."""
from functools import lru_cache
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageOps
from booth.imaging import crop_face, grade

DIRECTORY = Path(__file__).resolve().parents[1] / "assets" / "strips"
MANIFEST = json.loads((DIRECTORY / "manifest.json").read_text())
THEMES = MANIFEST


@lru_cache(maxsize=12)
def layers(theme, count):
    if theme not in THEMES or str(count) not in THEMES[theme]["layouts"]:
        raise ValueError("Unknown strip design")
    stem = f"{theme}-{count}"
    with Image.open(DIRECTORY / f"{stem}-base.png") as im:
        base = im.convert("RGB")
    with Image.open(DIRECTORY / f"{stem}-overlay.png") as im:
        overlay = im.convert("RGBA")
    return base, overlay


def compose_supplied(images, theme, name="Original"):
    count = len(images)
    base, overlay = layers(theme, count)
    canvas = base.copy()
    slots = THEMES[theme]["layouts"][str(count)]
    for image, (x0, y0, x1, y1) in zip(images, slots):
        photo = grade(crop_face(image, (x1-x0, y1-y0)), name)
        if THEMES[theme]["mono"]:
            photo = ImageOps.grayscale(photo).convert("RGB")
        if theme == "receipt":
            mask = Image.new("L", photo.size)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, photo.width-1, photo.height-1), radius=21, fill=255)
            canvas.paste(photo, (x0, y0), mask)
        else:
            canvas.paste(photo, (x0, y0))
    canvas.paste(overlay, (0, 0), overlay)
    return canvas
