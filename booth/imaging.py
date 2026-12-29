import cv2
import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFont

FILTERS = ["Original", "Vintage", "Black & White", "Warm", "Cool", "Cinematic", "Soft Glow", "Retro Film"]
# RGB channel gains and contrast, applied to the original on every render.
GRADES = {
    "Vintage": (1.07, 1.01, .91, .91),
    "Warm": (1.06, 1.01, .94, 1.02),
    "Cool": (.95, 1.01, 1.06, 1.01),
    "Cinematic": (1.02, 1.01, 1.04, 1.15),
    "Soft Glow": (1.035, 1.015, 1.00, .94),
    "Retro Film": (1.06, 1.02, .93, 1.08),
}


def grade(image, name):
    if name not in FILTERS:
        raise ValueError("Unknown filter")
    rgb = np.asarray(image.convert("RGB"))
    if name == "Original":
        return image.convert("RGB")
    if name == "Black & White":
        return Image.fromarray(cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB))
    r, g, b, contrast = GRADES[name]
    lut = np.clip((np.arange(256)[:, None] - 127.5) * contrast + 127.5, 0, 255)
    lut = np.clip(lut * np.array([r, g, b]), 0, 255).astype(np.uint8)
    out = cv2.LUT(rgb, lut.reshape(1, 256, 3))
    if name == "Soft Glow":
        out = cv2.addWeighted(out, .88, cv2.GaussianBlur(out, (0, 0), 5), .12, 0)
    if name in ("Vintage", "Retro Film"):
        # Deterministic fine grain, generated at the output size.
        rng = np.random.default_rng(42)
        noise = rng.normal(0, 2 if name == "Vintage" else 4, (*out.shape[:2], 1))
        out = np.clip(out.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def crop_face(image, size):
    rgb = np.asarray(image.convert("RGB"))
    h, w = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    scale = min(1, 640 / w)
    small = cv2.resize(gray, None, fx=scale, fy=scale) if scale < 1 else gray
    faces = _cascade.detectMultiScale(small, scaleFactor=1.15, minNeighbors=5, minSize=(30, 30))
    cx, cy = w / 2, h / 2
    if len(faces):
        x0 = min(f[0] for f in faces) / scale
        y0 = min(f[1] for f in faces) / scale
        x1 = max(f[0]+f[2] for f in faces) / scale
        y1 = max(f[1]+f[3] for f in faces) / scale
        cx, cy = (x0+x1)/2, (y0+y1)/2
    ratio = size[0] / size[1]
    cw, ch = min(w, h*ratio), min(h, w/ratio)
    left = int(max(0, min(w-cw, cx-cw/2)))
    top = int(max(0, min(h-ch, cy-ch/2)))
    return image.crop((left, top, left+int(cw), top+int(ch))).resize(size, Image.Resampling.LANCZOS)


def frame_size(width, height, count):
    margin = max(12, round(width * .045))
    header, footer, gap = round(width * .32), round(width * .23), margin
    fh = (height-header-footer-gap*(count-1)) // count
    if fh < 20:
        raise ValueError("Print dimensions too small")
    return margin, header, footer, gap, (width-2*margin, fh)


def compose(images, name, config, prepared=False):
    width, height = round(config.WIDTH_IN*config.DPI), round(config.HEIGHT_IN*config.DPI)
    margin, header, footer, gap, size = frame_size(width, height, len(images))
    canvas = Image.new("RGB", (width, height), "#171c29")
    draw = ImageDraw.Draw(canvas)
    def font(n):
        try:
            return ImageFont.truetype("DejaVuSans.ttf", n)
        except OSError:
            return ImageFont.load_default(size=n)
    draw.rectangle((margin, margin, width-margin, margin+3), fill="#a9f05a")
    draw.text((width/2, header*.57), config.EVENT, font=font(max(12, width//24)), anchor="mm", fill="white")
    for i, image in enumerate(images):
        photo = grade(image if prepared else crop_face(image, size), name)
        canvas.paste(photo, (margin, header+i*(size[1]+gap)))
    draw.text((width/2, height-footer/2), str(config.EVENT_DATE), font=font(max(12, width//28)), anchor="mm", fill="#a9f05a")
    return canvas
