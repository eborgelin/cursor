#!/usr/bin/env python3
"""Draw the app icons (requires Pillow). Writes nis2_kommun_demo/static/*.png."""

import os

from PIL import Image, ImageDraw, ImageFont

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nis2_kommun_demo", "static")
BLUE = (11, 61, 145, 255)
YELLOW = (254, 204, 0, 255)


def font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def shield(size, fg, bg):
    scale = 4
    s = size * scale
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    m = s * 0.08
    d.polygon([(m, m), (s - m, m), (s - m, s * 0.55), (s / 2, s - m), (m, s * 0.55)], fill=bg)
    f = font(int(s * 0.34))
    text = "N2"
    box = d.textbbox((0, 0), text, font=f)
    d.text(((s - (box[2] - box[0])) / 2 - box[0], s * 0.40 - (box[3] - box[1]) / 2 - box[1]), text, font=f, fill=fg)
    return im.resize((size, size), Image.LANCZOS)


def logo(width, height):
    scale = 4
    w, h = width * scale, height * scale
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im.paste(shield(h, YELLOW, BLUE).resize((h, h), Image.LANCZOS), (0, 0))
    d = ImageDraw.Draw(im)
    f = font(int(h * 0.34))
    d.text((h + h * 0.12, h * 0.3), "NIS2 Kommun", font=f, fill=BLUE)
    return im.resize((width, height), Image.LANCZOS)


def main():
    os.makedirs(STATIC, exist_ok=True)
    for name, size in (("appIcon.png", 36), ("appIcon_2x.png", 72)):
        shield(size, YELLOW, BLUE).save(os.path.join(STATIC, name), optimize=True)
    for name, size in (("appIconAlt.png", 36), ("appIconAlt_2x.png", 72)):
        shield(size, BLUE, YELLOW).save(os.path.join(STATIC, name), optimize=True)
    logo(160, 40).save(os.path.join(STATIC, "appLogo.png"), optimize=True)
    logo(320, 80).save(os.path.join(STATIC, "appLogo_2x.png"), optimize=True)


if __name__ == "__main__":
    main()
