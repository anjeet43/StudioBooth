"""Print palettes and original decorative artwork for the studio strips."""
import math
from PIL import Image, ImageDraw, ImageFont, ImageOps

THEMES = {
    "maroon": dict(label="Maroon & Cream", paper="#f8eee0", ink="#62222d", accent="#aa5960", motif="heart"),
    "lily": dict(label="Ivory Lily", paper="#f4f2e7", ink="#526451", accent="#9ba88a", motif="flower"),
    "midnight": dict(label="Midnight Blue", paper="#17263f", ink="#e8dfca", accent="#8199bf", motif="star"),
    "rose": dict(label="Dusty Rose", paper="#f0d9d8", ink="#703a51", accent="#bb7887", motif="heart"),
    "sage": dict(label="Sage Garden", paper="#e1e8d8", ink="#405c4d", accent="#819778", motif="flower"),
    "amber": dict(label="Amber Archive", paper="#f1d9ad", ink="#70401f", accent="#b67c43", motif="star"),
}


def font(size, serif=False):
    names = (["Georgia.ttf", "/System/Library/Fonts/Supplemental/Georgia.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"] if serif else
             ["DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def motif(draw, x, y, r, kind, color):
    if kind == "heart":
        pts = []
        for i in range(65):
            t = 2*math.pi*i/64
            pts.append((x+r*math.sin(t)**3, y-r*(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))/16))
        draw.polygon(pts, fill=color)
    elif kind == "flower":
        for i in range(6):
            a = math.pi*i/3
            px, py = x+math.cos(a)*r*.55, y+math.sin(a)*r*.55
            draw.ellipse((px-r*.34, py-r*.34, px+r*.34, py+r*.34), fill=color)
    else:
        draw.polygon([(x,y-r),(x+r*.27,y-r*.27),(x+r,y),(x+r*.27,y+r*.27),
                      (x,y+r),(x-r*.27,y+r*.27),(x-r,y),(x-r*.27,y-r*.27)], fill=color)


def geometry(w, h, count):
    pad = max(8, round(w*.085))
    header, footer, gap = round(w*.40), round(w*.34), round(w*.055)
    fh = (h-header-footer-gap*(count-1))//count
    if fh < 20 or w-2*pad < 20:
        raise ValueError("Print dimensions too small")
    return pad, header, footer, gap, (w-2*pad, fh)


def render(images, theme, width, height, grade_fn=None, event="Ahouba TechFest", date=""):
    t = THEMES[theme]
    pad, head, foot, gap, size = geometry(width, height, len(images))
    paper, ink, accent = t["paper"], t["ink"], t["accent"]
    canvas = Image.new("RGB", (width, height), paper)
    d = ImageDraw.Draw(canvas)
    line = max(1, width//180)
    d.rectangle((pad//3, pad//3, width-pad//3, height-pad//3), outline=ink, width=line)
    for y in range(head, height-foot, max(20, width//6)):
        for x in (pad//2, width-pad//2):
            motif(d, x, y, max(3, width*.012), t["motif"], accent)
    d.text((width/2, head*.36), "AHOUBA 4.O", font=font(max(12,width//13), True), fill=ink, anchor="mm")
    d.text((width/2, head*.73), event.upper(), font=font(max(8,width//31)), fill=ink, anchor="mm")
    for i, im in enumerate(images):
        y = head+i*(size[1]+gap)
        border = max(2, width//100)
        d.rectangle((pad-border, y-border, width-pad+border-1, y+size[1]+border-1), fill=ink)
        photo = grade_fn(im) if grade_fn else im
        canvas.paste(ImageOps.fit(photo, size, method=Image.Resampling.LANCZOS), (pad,y))
        # A small tape accent sits in the gap and never covers faces.
        tw, th = width*.22, max(3,width*.025)
        x = pad+width*.05 if i%2 == 0 else width-pad-width*.05-tw
        d.polygon([(x,y-th),(x+tw,y-th),(x+tw-2,y+th/2),(x+2,y+th/2)], fill=accent)
    d.text((width/2, height-foot*.63), "Little moments, big memories",
           font=font(max(9,width//25), True), fill=ink, anchor="mm")
    d.text((width/2, height-foot*.30), str(date), font=font(max(8,width//34)), fill=ink, anchor="mm")
    return canvas


def sample(count):
    """Neutral illustrated placeholders for theme previews."""
    images = []
    for i in range(count):
        im = Image.new("RGB", (420, 300), ["#c6a893","#a6b2bb","#bcaaa8","#a5b39e"][i%4])
        d = ImageDraw.Draw(im)
        d.ellipse((255,-50,440,135), fill="#e3cbb2")
        x = 190 + (i%3-1)*24
        d.ellipse((x-102,185,x+108,370), fill="#465163")
        d.rounded_rectangle((x-25,145,x+27,219), radius=15, fill="#bb8772")
        d.ellipse((x-57,35,x+57,172), fill="#d3a18a")
        d.pieslice((x-64,19,x+63,121), 175, 360, fill="#38313a")
        d.arc((x-22,110,x+23,139), 5, 175, fill="#80554f", width=3)
        images.append(im)
    return images
