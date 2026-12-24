#!/usr/bin/env python3
"""Draw every picture in static/img. All of it is original, so no Ubuntu
artwork is shipped. Only needed again if you change a drawing.

Shapes are drawn at 8x on a 48-unit grid and scaled down for smooth edges.
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "static" / "img"
UNIT = 8
ORANGE, PURPLE, DARK, WHITE = "#dd4814", "#77216f", "#3c3b37", "#ffffff"


class Icon:
    def __init__(self):
        self.image = Image.new("RGBA", (48 * UNIT, 48 * UNIT), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)

    @staticmethod
    def scale(points):
        return [p * UNIT for p in points]

    def box(self, x0, y0, x1, y1, fill, radius=0, line=None, width=1.5):
        self.draw.rounded_rectangle(self.scale((x0, y0, x1, y1)), radius * UNIT, fill,
                                    line, int(width * UNIT) if line else 0)

    def oval(self, x0, y0, x1, y1, fill=None, line=None, width=1.5):
        self.draw.ellipse(self.scale((x0, y0, x1, y1)), fill, line, int(width * UNIT) if line else 0)

    def shape(self, points, fill):
        self.draw.polygon(self.scale(points), fill)

    def line(self, points, fill, width=2.0):
        self.draw.line(self.scale(points), fill, int(width * UNIT), joint="curve")

    def arc(self, x0, y0, x1, y1, start, end, fill, width=2.0):
        self.draw.arc(self.scale((x0, y0, x1, y1)), start, end, fill, int(width * UNIT))

    def save(self, name):
        self.image.resize((48, 48), Image.LANCZOS).save(OUT / name, optimize=True)


def star_points(cx, cy, radius):
    import math
    return [value for i in range(10) for value in (
        cx + (radius if i % 2 == 0 else radius * 0.42) * math.sin(math.pi * i / 5),
        cy - (radius if i % 2 == 0 else radius * 0.42) * math.cos(math.pi * i / 5))]


def icons():
    i = Icon()  # retro patches: a shield with a tick
    i.shape((24, 3, 42, 9, 41, 27, 35, 37, 24, 45, 13, 37, 7, 27, 6, 9), "#4e154a")
    i.shape((24, 6, 39, 11, 38, 26, 33, 35, 24, 41.5, 15, 35, 10, 26, 9, 11), PURPLE)
    i.line((15, 24, 22, 31, 34, 16), WHITE, 4.5)
    i.save("cat-retro-patches.png")

    i = Icon()  # accessories: a pocket calculator
    i.box(9, 3, 39, 45, "#6f6b64", 4, "#4c4944")
    i.box(13, 8, 35, 17, "#cfe3b4", 1.5, "#4c4944", 1)
    for row in range(3):
        for column in range(3):
            last = row == 2 and column == 2
            i.box(13 + column * 8, 21 + row * 7.5, 19 + column * 8, 26 + row * 7.5,
                  ORANGE if last else "#f2f1f0", 1)
    i.save("cat-accessories.png")

    i = Icon()  # education: a graduation cap
    i.shape((11, 24, 37, 24, 37, 35, 31, 39, 17, 39, 11, 35), "#2b4a6b")
    i.shape((24, 9, 46, 20, 24, 31, 2, 20), "#3f6d9e")
    i.line((24, 20, 41, 24, 41, 34), "#f0b429", 1.8)
    i.oval(38.5, 33, 43.5, 40, "#f0b429")
    i.save("cat-education.png")

    i = Icon()  # games: a gamepad
    i.box(3, 14, 45, 35, "#55524b", 10)
    i.oval(2, 18, 18, 41, "#55524b")
    i.oval(30, 18, 46, 41, "#55524b")
    i.box(9, 22, 20, 25.5, "#f2f1f0", 1)
    i.box(12.7, 18.2, 16.3, 29.3, "#f2f1f0", 1)
    for x, y, colour in ((33, 17, "#f0b429"), (33, 26, "#6aa84f"), (28.5, 21.5, "#3f6d9e"), (37.5, 21.5, ORANGE)):
        i.oval(x, y, x + 5, y + 5, colour)
    i.save("cat-games.png")

    i = Icon()  # graphics: a painter's palette
    i.oval(3, 7, 45, 42, "#c99a5b", "#8f6a37")
    i.oval(26, 28, 35, 36, (0, 0, 0, 0), "#8f6a37")
    for x, y, colour in ((10, 20, ORANGE), (16, 12, "#f0b429"), (26, 11, "#6aa84f"),
                         (35, 17, "#3f6d9e"), (12, 29, PURPLE)):
        i.oval(x, y, x + 7, y + 7, colour)
    i.save("cat-graphics.png")

    i = Icon()  # internet: a globe
    i.oval(4, 4, 44, 44, "#3f7fb5", "#28567d")
    i.oval(15, 4, 33, 44, None, "#cfe4f5", 1.6)
    for points in ((24, 5, 24, 43), (5, 24, 43, 24), (9, 14, 39, 14), (9, 34, 39, 34)):
        i.line(points, "#cfe4f5", 1.6)
    i.save("cat-internet.png")

    i = Icon()  # office: a page with text and a chart
    i.box(9, 3, 39, 45, WHITE, 2, "#8b867d")
    for y, x1 in ((10, 34), (15, 34), (20, 28)):
        i.box(14, y, x1, y + 2, "#b5b0a7")
    for x, top, colour in ((14, 33, "#3f6d9e"), (21, 28, ORANGE), (28, 25, "#6aa84f")):
        i.box(x, top, x + 5, 40, colour)
    i.save("cat-office.png")

    i = Icon()  # programming: a terminal
    i.box(3, 7, 45, 41, "#300a24", 3, "#8b867d", 2)
    i.line((11, 17, 18, 23, 11, 29), WHITE, 3)
    i.box(21, 28, 33, 31, ORANGE)
    i.save("cat-programming.png")

    i = Icon()  # sound & video: two notes
    i.shape((17, 10, 39, 5, 39, 12, 17, 17), DARK)
    i.box(17, 10, 20, 36, DARK)
    i.box(36, 5, 39, 31, DARK)
    i.oval(8, 31, 20, 41, ORANGE)
    i.oval(27, 26, 39, 36, ORANGE)
    i.save("cat-sound-video.png")

    i = Icon()  # system: a gear
    import math
    for step in range(8):
        a = math.pi * step / 4
        cos, sin = math.cos(a), math.sin(a)
        corners = ((12, -4.5), (21, -3.2), (21, 3.2), (12, 4.5))
        i.shape([v for r, t in corners for v in (24 + r * cos - t * sin, 24 + r * sin + t * cos)], "#6f6b64")
    i.oval(9, 9, 39, 39, "#6f6b64")
    i.oval(16.5, 16.5, 31.5, 31.5, "#f2f1f0", "#4c4944")
    i.save("cat-system.png")

    i = Icon()  # the store: a shopping bag
    i.arc(15, 3, 33, 25, 180, 360, "#8f2f0c", 3)
    i.shape((8, 15, 40, 15, 43, 44, 5, 44), ORANGE)
    i.box(8, 15, 40, 18, "#8f2f0c")
    i.line((24, 23, 24, 35), WHITE, 4)
    i.shape((16, 32, 32, 32, 24, 40), WHITE)
    i.save("bag.png")


def stars():
    for half_stars in range(2, 11):
        big = Image.new("RGBA", (80 * UNIT, 16 * UNIT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(big)
        lit = Image.new("RGBA", big.size, (0, 0, 0, 0))
        lit_draw = ImageDraw.Draw(lit)
        for n in range(5):
            points = [p * UNIT for p in star_points(8 + n * 16, 8.6, 7.4)]
            draw.polygon(points, "#d6d1c9")
            lit_draw.polygon(points, "#f08a24")
        width = half_stars * 8 * UNIT
        big.paste(lit.crop((0, 0, width, big.height)), (0, 0), lit.crop((0, 0, width, big.height)))
        big.resize((80, 16), Image.LANCZOS).save(OUT / f"stars-{half_stars:02d}.png", optimize=True)


def gradient(name, height, top, bottom, width=4):
    image = Image.new("RGB", (width, height))
    a, b = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (top, bottom))
    for y in range(height):
        t = y / max(height - 1, 1)
        image.paste(tuple(round(p + (q - p) * t) for p, q in zip(a, b)), (0, y, width, y + 1))
    image.save(OUT / name, optimize=True)


def chrome():
    gradient("wallpaper.png", 900, "#2c001e", "#5e2750")
    gradient("titlebar.png", 30, "#5b5953", "#3c3b37")
    gradient("selected.png", 30, "#ee6a3a", "#dd4814")
    gradient("button.png", 40, "#f07746", "#dd4814")
    gradient("banner.png", 90, "#8d3483", "#77216f")

    # Close, minimise, maximise: on the left, as Lucid famously moved them.
    big = Image.new("RGBA", (60 * UNIT, 18 * UNIT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    for n, colour in enumerate((ORANGE, "#8b867d", "#8b867d")):
        x = 2 + n * 19
        draw.ellipse([v * UNIT for v in (x, 2, x + 14, 16)], colour, "#2f2e2a", UNIT)
    w = int(1.6 * UNIT)
    draw.line([v * UNIT for v in (6.2, 6.2, 11.8, 11.8)], "#3c1405", w)
    draw.line([v * UNIT for v in (11.8, 6.2, 6.2, 11.8)], "#3c1405", w)
    draw.line([v * UNIT for v in (24.5, 9, 31.5, 9)], "#2f2e2a", w)
    draw.rectangle([v * UNIT for v in (44, 6, 50, 12)], None, "#2f2e2a", w)
    big.resize((60, 18), Image.LANCZOS).save(OUT / "window-buttons.png", optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    icons()
    stars()
    chrome()
