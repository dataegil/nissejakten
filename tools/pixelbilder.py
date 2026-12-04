"""Lager pikselbilder til oppgavene. Krever Pillow (pip install pillow).

    python tools/pixelbilder.py ow-oppgaver/bilder                  # alle bildene
    python tools/pixelbilder.py mine-oppgaver/bilder basil surfenisse  # utvalgte (se BILDER nederst)

Hvert bilde tegnes på et lite rutenett (80 x 56) og forstørres 8x uten utjevning.
"""
import os
import random
import sys

from PIL import Image

W, H, SCALE = 80, 56, 8
BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


C = {k: rgb(v) for k, v in {
    "night": "#0b0b1e", "sky": "#1d2b53", "star": "#fff4e8", "snow": "#fff4e8", "snowshade": "#c2c8e0",
    "ginger": "#a0522d", "gingerdark": "#7a3b1c", "door": "#4a2410", "icing": "#fff4e8",
    "light": "#ffd23f", "red": "#e4002b", "green": "#1fbf5f", "darkgreen": "#0b6b3a", "blue": "#29adff",
    "marble": "#f0f0f5", "marbleshade": "#c2c8e0", "alu": "#9aa0b5", "glassframe": "#5f574f",
    "water": "#1d2b53", "wave": "#3a5ba8", "city": "#2a2a4a", "moon": "#fff1b0", "deer": "#7a4a22",
    "brick": "#b03a2e", "brickdark": "#7a2418", "gold": "#ffb000", "teal": "#1aa59a",
    "daysky": "#29adff", "daysky2": "#8fd3ff", "sea": "#1a6fc4", "foam": "#e8f6ff", "sand": "#f2d38a",
    "skin": "#ffc9a0", "board": "#ffd23f", "black": "#1a1a2e",
    "flame": "#ff7a00", "smoke": "#c2c3c7", "palm": "#0e8a45", "trunk": "#8a5a2b",
    "rain": "#8fd3ff", "hill": "#123d2c", "yellowhouse": "#ffd23f", "whitehouse": "#fff4e8",
}.items()}


class Canvas:
    def __init__(self, seed):
        self.img = Image.new("RGB", (W, H))
        self.px = self.img.load()
        self.rnd = random.Random(seed)

    def put(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.px[x, y] = c

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.put(x, y, c)

    def poly(self, pts, c):
        """Fyll et polygon (punkt-i-polygon per piksel)."""
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            for x in range(int(min(xs)), int(max(xs)) + 1):
                inside = False
                j = len(pts) - 1
                for i in range(len(pts)):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if (yi > y + 0.5) != (yj > y + 0.5) and x + 0.5 < (xj - xi) * (y + 0.5 - yi) / (yj - yi) + xi:
                        inside = not inside
                    j = i
                if inside:
                    self.put(x, y, c)

    def sky(self, until):
        for y in range(H):
            for x in range(W):
                t = y / until
                self.px[x, y] = C["sky"] if (BAYER[(y % 4) * 4 + x % 4] + 0.5) / 16 < t else C["night"]

    def stars(self, n, max_y):
        for _ in range(n):
            self.put(self.rnd.randrange(W), self.rnd.randrange(max_y), C["star"])

    def snowflakes(self, n, max_y):
        for _ in range(n):
            x, y = self.rnd.randrange(W), self.rnd.randrange(max_y)
            if self.px[x, y] in (C["night"], C["sky"]):
                self.px[x, y] = C["star"]

    def save(self, path):
        self.img.resize((W * SCALE, H * SCALE), Image.NEAREST).save(path)
        print("lagret", path)


def pepperkake_hvite_hus(path):
    """Det hvite hus som pepperkakehus (luke 9)."""
    c = Canvas(909)
    c.sky(50)
    c.stars(30, 20)
    # Glasurplate
    for y in range(46, H):
        for x in range(W):
            c.put(x, y, C["snow"] if (x * 5 + y * 3) % 13 else C["snowshade"])
    # Hovedbygning
    c.rect(10, 22, 69, 45, C["ginger"])
    for x in range(10, 70):  # glasurkant og balustrade på taket
        c.put(x, 21, C["icing"])
        if x % 2 == 0:
            c.put(x, 20, C["icing"])
        c.put(x, 45, C["icing"])
    for y in range(21, 46):
        c.put(10, y, C["icing"])
        c.put(69, y, C["icing"])
    # Vinduer i to etasjer, med glasur over
    for x0 in list(range(13, 30, 5)) + list(range(52, 67, 5)):
        for y0 in (25, 35):
            c.rect(x0, y0, x0 + 2, y0 + 4, C["light"])
            c.rect(x0 - 1, y0 - 1, x0 + 3, y0 - 1, C["icing"])
            c.put(x0 + 1, y0 + 2, C["gingerdark"])
    # Portiko med gavl og søyler
    c.poly([(30, 21.5), (40, 11), (50, 21.5)], C["icing"])
    c.poly([(32.5, 20.5), (40, 13.5), (47.5, 20.5)], C["ginger"])
    c.put(40, 17, C["red"])
    for x0 in (32, 36, 42, 46):
        c.rect(x0, 22, x0 + 1, 44, C["icing"])
    c.rect(38, 37, 41, 44, C["door"])
    c.put(40, 41, C["light"])
    c.rect(37, 26, 42, 30, C["light"])
    # Flagg
    for y in range(5, 12):
        c.put(40, y, C["icing"])
    c.rect(41, 5, 45, 8, C["red"])
    for x in range(41, 46):
        if x % 2:
            c.put(x, 6, C["icing"])
    c.rect(41, 5, 42, 6, C["blue"])
    # Godterier langs taket og ved foten
    for i, x in enumerate(range(12, 69, 4)):
        c.put(x, 19, (C["red"], C["green"], C["light"])[i % 3])
    for x0 in (4, 74):
        c.rect(x0 - 2, 40, x0 + 2, 45, C["darkgreen"])
        c.rect(x0 - 1, 38, x0 + 1, 39, C["darkgreen"])
        c.put(x0, 41, C["red"])
        c.put(x0 - 1, 43, C["light"])
    for x in range(14, 68, 6):
        c.put(x, 47, C["red"])
        c.put(x + 3, 48, C["green"])
    c.snowflakes(40, 19)
    c.save(path)


def operaen_oslo(path):
    """Operaen i Oslo med nissens slede på himmelen (luke 24)."""
    c = Canvas(2424)
    c.sky(44)
    c.stars(35, 24)
    c.rect(8, 5, 11, 8, C["moon"])
    c.rect(9, 4, 10, 9, C["moon"])
    # Byen bak (høye, smale bygg)
    for x0, top, w in ((50, 16, 3), (54, 13, 3), (58, 18, 2), (61, 11, 3), (65, 15, 3), (69, 19, 4), (74, 14, 3)):
        c.rect(x0, top, x0 + w - 1, 32, C["city"])
        for y in range(top + 2, 31, 3):
            for x in range(x0, x0 + w):
                if c.rnd.random() < 0.35:
                    c.put(x, y, C["light"])
    # Sceneturmen
    c.rect(46, 19, 58, 30, C["marbleshade"])
    for x in range(47, 58, 2):
        for y in range(20, 30):
            c.put(x, y, C["alu"])
    # Bygningskropp: glassfasade og vegg
    c.rect(30, 31, 48, 43, C["light"])
    for x in range(30, 49, 3):
        for y in range(31, 44):
            c.put(x, y, C["glassframe"])
    for y in range(31, 44, 4):
        for x in range(30, 49):
            c.put(x, y, C["glassframe"])
    c.rect(49, 31, 77, 43, C["marbleshade"])
    for x in range(52, 76, 4):
        c.rect(x, 35, x + 1, 37, C["light"])
    # Det skrå marmortaket som går rett ned i fjorden
    c.poly([(0, 47), (28, 29), (78, 29), (78, 31.5), (34, 31.5), (14, 47)], C["marble"])
    for i in range(0, 26, 3):  # skygge-linjer i taket
        c.put(4 + i, 45 - int(i * 0.62), C["marbleshade"])
    # Fjorden med speilinger
    for y in range(44, H):
        for x in range(W):
            if c.px[x, y] != C["marble"]:
                c.put(x, y, C["water"])
    for y in range(45, H, 2):
        for x in range(31, 48):
            if (x + y) % 3 == 0:
                c.put(x, y, C["light"])
        for x in range(0, W, 7):
            c.put(x + (y % 5), y, C["wave"])
    # Nissens slede med reinsdyr
    for k, x0 in enumerate((44, 50, 56)):
        y0 = 7 - k
        c.rect(x0, y0, x0 + 3, y0 + 1, C["deer"])
        c.put(x0 + 4, y0 - 1, C["deer"])
        c.put(x0, y0 + 2, C["deer"])
        c.put(x0 + 3, y0 + 2, C["deer"])
        c.put(x0 + 4, y0 - 2, C["deer"])
    c.put(60, 3, C["red"])  # Rudolfs nese
    for x in range(36, 57):
        c.put(x, 9 - (x - 36) // 7, C["light"])  # seletøy
    c.rect(30, 8, 36, 10, C["red"])
    c.rect(29, 11, 37, 11, C["light"])
    c.rect(32, 6, 33, 7, C["red"])
    c.put(32, 5, C["icing"])
    c.put(33, 7, C["icing"])
    c.snowflakes(30, 26)
    c.save(path)


def basil_katedralen(path):
    """Basil-katedralen på Den røde plass i Moskva, en snøfull julenatt."""
    c = Canvas(1111)
    c.sky(46)
    c.stars(30, 14)

    def onion(cx, top, w, a, b, pattern):
        """Løkkuppel: spiss, bred buk og smal hals. Mønster: diag, band, zig, check."""
        h = int(w * 1.3)
        c.put(cx, top - 2, C["gold"])
        c.put(cx, top - 1, C["gold"])
        for i in range(h):
            t = i / (h - 1)
            half = (w / 2) * (1.15 * (t ** 0.6) if t < 0.7 else 1.15 * (0.7 ** 0.6) - (t - 0.7) * 1.9)
            half = max(0.6, half)
            for x in range(int(cx - half + 0.5), int(cx + half + 0.5) + 1):
                y = top + i
                if pattern == "diag":
                    col = a if (x + y) % 4 < 2 else b
                elif pattern == "band":
                    col = a if (y // 2) % 2 else b
                elif pattern == "zig":
                    col = a if (y + abs(x - cx) % 4) % 3 else b
                else:
                    col = a if (x + y) % 2 else b
                c.put(x, y, col)
        return top + h

    def drum(cx, y0, y1, w):
        c.rect(cx - w // 2, y0, cx + w // 2, y1, C["brick"])
        for y in range(y0 + 2, y1, 4):
            c.rect(cx - w // 2 + 1, y, cx - w // 2 + 1, y + 1, C["black"])
            c.rect(cx + w // 2 - 1, y, cx + w // 2 - 1, y + 1, C["black"])
        c.rect(cx - w // 2, y0, cx + w // 2, y0, C["icing"])

    # Midttårnet med telttak
    c.poly([(36, 30), (40, 7), (44, 30)], C["darkgreen"])
    for y in range(9, 30, 3):
        for x in range(36, 45):
            if c.px[x, y] == C["darkgreen"] and x % 2 == 0:
                c.put(x, y, C["gold"])
    onion(40, 4, 4, C["gold"], C["light"], "band")
    drum(40, 30, 40, 9)
    # Løkkuplene rundt
    for cx, top, w, a, b, pat, base in (
        (14, 20, 8, C["red"], C["green"], "diag", 40), (66, 20, 8, C["blue"], C["icing"], "zig", 40),
        (25, 12, 9, C["light"], C["green"], "zig", 40), (55, 12, 9, C["red"], C["icing"], "diag", 40),
        (32, 21, 6, C["teal"], C["light"], "check", 40), (48, 21, 6, C["green"], C["red"], "band", 40),
    ):
        y = onion(cx, top, w, a, b, pat)
        drum(cx, y, base, w - 2)
    # Hovedbygningen med buer
    c.rect(6, 40, 73, 48, C["brick"])
    c.rect(6, 40, 73, 40, C["icing"])
    for x0 in range(9, 72, 6):
        c.rect(x0, 43, x0 + 2, 48, C["brickdark"])
        c.put(x0 + 1, 42, C["brickdark"])
    # Snø på plassen, juletre og snøfall
    for y in range(49, H):
        for x in range(W):
            c.put(x, y, C["snow"] if (x * 3 + y * 7) % 11 else C["snowshade"])
    c.poly([(1, 49), (4, 37), (7, 49)], C["darkgreen"])
    for x, y in ((3, 42), (5, 45), (2, 47), (4, 39)):
        c.put(x, y, C["light"] if (x + y) % 2 else C["red"])
    c.snowflakes(45, 40)
    c.save(path)


def surfenissen_sydney(path):
    """Nissen på sommerferie: surfer i Sydney, med Operahuset i bakgrunnen."""
    c = Canvas(2020)
    for y in range(H):  # lys sommerhimmel
        for x in range(W):
            t = y / 30
            c.px[x, y] = C["daysky2"] if (BAYER[(y % 4) * 4 + x % 4] + 0.5) / 16 < t else C["daysky"]
    c.rect(64, 4, 69, 9, C["light"])  # sol
    c.rect(63, 5, 70, 8, C["light"])
    # Havnebrua i det fjerne
    for x in range(30, 56):
        t = (x - 43) / 13
        y = int(22 + 9 * t * t)
        c.put(x, y, C["alu"])
        c.put(x, 31, C["alu"])
        if x % 3 == 0:
            for yy in range(y, 31):
                c.put(x, yy, C["alu"])
    # Operahuset: brede, seilformede skall som overlapper, på en plattform
    c.rect(1, 31, 31, 33, C["marbleshade"])
    for x0, w, h, flip in ((2, 9, 8, False), (8, 10, 12, False), (15, 10, 14, False), (21, 9, 10, True), (25, 7, 6, True)):
        if flip:
            pts = [(x0, 31), (x0 + w - 3, 31 - h + 2), (x0 + w - 1, 31 - h), (x0 + w, 31)]
        else:
            pts = [(x0, 31), (x0 + 1, 31 - h), (x0 + 3, 31 - h + 2), (x0 + w, 31)]
        c.poly(pts, C["marble"])
        sx = x0 + (w - 3 if flip else 2)
        for y in range(31 - h + 3, 31):
            c.put(sx, y, C["marbleshade"])
    # Havet
    for y in range(33, H):
        for x in range(W):
            c.put(x, y, C["sea"] if (x + y * 3) % 9 else C["wave"])
    # Stor bølge til høyre
    c.poly([(46, 56), (52, 40), (60, 33), (70, 30), (78, 33), (79, 56)], C["teal"])
    c.poly([(66, 56), (70, 40), (74, 35), (78, 36), (79, 56)], C["sea"])
    for x in range(52, 79):
        y = int(30 + ((x - 70) / 9) ** 2 * 3) if x >= 61 else int(33 + (61 - x) * 0.8)
        c.put(x, y, C["foam"])
        c.put(x, y + 1, C["foam"] if x % 2 else C["teal"])
    for x, y in ((71, 31), (73, 32), (75, 34), (76, 36), (77, 38)):
        c.put(x, y, C["foam"])
    # Nissen på surfebrettet
    c.poly([(44, 44), (46, 42), (60, 40), (62, 41), (47, 45)], C["board"])
    for x in range(48, 58, 3):
        c.put(x, 43 - (x - 48) // 6, C["red"])
    sx, sy = 51, 26
    c.rect(sx + 1, sy, sx + 4, sy + 1, C["red"])        # lue
    c.put(sx + 5, sy + 1, C["icing"])                    # dusk
    c.rect(sx, sy + 2, sx + 5, sy + 2, C["icing"])      # luekant
    c.rect(sx + 1, sy + 3, sx + 4, sy + 4, C["skin"])   # ansikt
    c.rect(sx + 1, sy + 3, sx + 4, sy + 3, C["black"])  # solbriller
    c.rect(sx, sy + 5, sx + 5, sy + 6, C["icing"])      # skjegg
    c.rect(sx, sy + 7, sx + 5, sy + 10, C["red"])       # kropp
    c.rect(sx, sy + 9, sx + 5, sy + 9, C["black"])      # belte
    c.put(sx + 2, sy + 9, C["gold"])
    c.rect(sx - 3, sy + 6, sx - 1, sy + 6, C["red"])    # armer ut for balanse
    c.rect(sx + 6, sy + 6, sx + 8, sy + 6, C["red"])
    c.put(sx - 4, sy + 6, C["skin"])
    c.put(sx + 9, sy + 6, C["skin"])
    c.rect(sx, sy + 11, sx + 1, sy + 14, C["red"])      # bein
    c.rect(sx + 4, sy + 11, sx + 5, sy + 14, C["red"])
    c.rect(sx - 1, sy + 15, sx + 1, sy + 15, C["black"])
    c.rect(sx + 4, sy + 15, sx + 6, sy + 15, C["black"])
    # Strand med juletre i nedre venstre hjørne
    c.poly([(0, 47), (14, 50), (24, 56), (0, 56)], C["sand"])
    c.poly([(5, 51), (8, 40), (11, 51)], C["darkgreen"])
    c.rect(7, 51, 8, 52, C["deer"])
    for x, y in ((8, 42), (7, 45), (9, 47), (6, 49), (10, 50)):
        c.put(x, y, C["red"] if (x + y) % 2 else C["light"])
    c.put(8, 39, C["light"])
    c.save(path)


def rakett_florida(path):
    """Rakettoppskyting med nisselue i Florida, sleden flyr ved siden av (luke 9)."""
    c = Canvas(1968)
    c.sky(50)
    c.stars(40, 30)
    c.rect(66, 4, 72, 9, C["moon"])  # månen (Apollo 8!)
    c.rect(65, 5, 73, 8, C["moon"])
    c.put(68, 6, C["snowshade"])
    c.put(70, 8, C["snowshade"])
    # Bakke og palmer
    c.rect(0, 50, W - 1, H - 1, C["hill"])
    for px_, h in ((6, 14), (12, 10), (70, 12), (76, 15)):
        c.rect(px_, 50 - h, px_, 49, C["trunk"])
        for dx, dy in ((-3, 1), (-2, 0), (-1, 0), (1, 0), (2, 0), (3, 1), (-4, 2), (4, 2), (0, -1)):
            c.put(px_ + dx, 50 - h + dy, C["palm"])
    # Utskytningstårn
    for y in range(12, 50):
        c.put(28, y, C["alu"])
        c.put(32, y, C["alu"])
        if y % 3 == 0:
            c.rect(28, y, 32, y, C["alu"])
    c.rect(32, 20, 37, 20, C["alu"])
    # Røyk og flamme
    for cx, cy, r in ((40, 50, 6), (32, 51, 5), (48, 51, 5), (25, 52, 4), (55, 52, 4)):
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r - 2, cx + r + 3):
                if ((x - cx) / (r + 2)) ** 2 + ((y - cy) / r) ** 2 <= 1:
                    c.put(x, y, C["smoke"] if (x + y) % 5 else C["snowshade"])
    c.poly([(37, 40), (40, 48), (43, 40)], C["flame"])
    c.poly([(38.5, 40), (40, 45), (41.5, 40)], C["light"])
    # Raketten med nisselue på toppen
    c.rect(37, 14, 42, 39, C["icing"])
    for y in (20, 30, 36):
        c.rect(37, y, 42, y, C["black"])
    c.rect(38, 24, 41, 25, C["blue"])
    c.poly([(36, 39), (37, 33), (37, 39)], C["red"])
    c.poly([(43, 39), (43, 33), (44, 39)], C["red"])
    c.poly([(36.5, 14), (39.5, 5), (42.5, 14)], C["red"])   # nisselue-nese
    c.rect(37, 13, 42, 14, C["icing"])                       # luekant
    c.rect(40, 4, 41, 5, C["icing"])                         # dusk
    # Sleden og reinsdyrene flyr ved siden av
    for k, x0 in enumerate((14, 19, 24)):
        y0 = 18 - k * 2
        c.rect(x0, y0, x0 + 2, y0 + 1, C["deer"])
        c.put(x0 + 3, y0 - 1, C["deer"])
        c.put(x0, y0 + 2, C["deer"])
        c.put(x0 + 2, y0 + 2, C["deer"])
    c.put(27, 13, C["red"])
    for x in range(8, 25):
        c.put(x, 20 - (x - 8) // 6, C["light"])
    c.rect(3, 19, 8, 21, C["red"])
    c.rect(2, 22, 9, 22, C["light"])
    c.rect(5, 17, 6, 18, C["red"])
    c.put(5, 16, C["icing"])
    c.save(path)


def bryggen_pepperkake(path):
    """Bryggen i Bergen som pepperkakehus, i regnvær (luke 10)."""
    c = Canvas(1991)
    c.sky(40)
    # Fjellet bak med lys i husene
    c.poly([(0, 30), (12, 14), (24, 10), (38, 13), (52, 9), (66, 14), (79, 20), (79, 34), (0, 34)], C["hill"])
    for _ in range(25):
        x, y = c.rnd.randrange(80), c.rnd.randrange(14, 33)
        if c.px[x, y] == C["hill"]:
            c.put(x, y, C["light"])
    # Husrekka: høye, smale gavlhus i pepperkake med farget glasur
    colors = [C["red"], C["yellowhouse"], C["whitehouse"], C["red"], C["whitehouse"], C["yellowhouse"], C["red"], C["whitehouse"]]
    x0 = 2
    for k, col in enumerate(colors):
        w = 9
        top = 22 + (k * 3) % 5
        c.rect(x0, top, x0 + w - 1, 46, C["ginger"])
        c.poly([(x0 - 0.5, top + 0.5), (x0 + w / 2, top - 8), (x0 + w + 0.5, top + 0.5)], C["gingerdark"])
        c.poly([(x0 + 1, top), (x0 + w / 2, top - 6), (x0 + w - 1, top)], C["ginger"])
        for y in range(top, 47):  # glasurkanter i husets farge
            c.put(x0, y, col)
            c.put(x0 + w - 1, y, col)
        for i in range(0, w // 2 + 1):  # glasur langs gavlen
            c.put(x0 + i, top - int(i * 8 / (w / 2)) + 0, col)
            c.put(x0 + w - 1 - i, top - int(i * 8 / (w / 2)) + 0, col)
        for wy in (top + 4, top + 11, top + 18):  # vinduer
            if wy < 42:
                c.rect(x0 + 2, wy, x0 + 3, wy + 2, C["light"])
                c.rect(x0 + 5, wy, x0 + 6, wy + 2, C["light"])
        c.rect(x0 + 3, 42, x0 + 5, 46, C["door"])
        c.put(x0 + 4, top - 3, C["light"] if k % 2 else C["red"])  # godteri i gavlen
        x0 += w + 0
    # Kaia og vannet
    c.rect(0, 47, W - 1, 48, C["deer"])
    for y in range(49, H):
        for x in range(W):
            c.put(x, y, C["water"] if (x + y * 2) % 7 else C["wave"])
    for x in range(4, 76, 9):
        for y in range(50, H, 2):
            c.put(x + 3, y, C["light"])
    # Regn (Bergen!)
    for _ in range(70):
        x, y = c.rnd.randrange(W), c.rnd.randrange(46)
        c.put(x, y, C["rain"])
        c.put(x - 1, y + 1, C["rain"])
    c.save(path)


BILDER = {
    "pepperkakehus": (pepperkake_hvite_hus, "luke09-pepperkakehus.png"),
    "operaen": (operaen_oslo, "luke24-operaen.png"),
    "basil": (basil_katedralen, "basil-katedralen.png"),
    "rakett": (rakett_florida, "luke09-rakett.png"),
    "bryggen": (bryggen_pepperkake, "luke10-bryggen.png"),
    "surfenisse": (surfenissen_sydney, "surfenisse-sydney.png"),
}

if __name__ == "__main__":
    # python tools/pixelbilder.py <mappe> [navn ...]   (navn: se BILDER; uten navn lages alle)
    out = sys.argv[1] if len(sys.argv) > 1 else "ow-oppgaver/bilder"
    names = sys.argv[2:] or list(BILDER)
    os.makedirs(out, exist_ok=True)
    for name in names:
        fn, filename = BILDER[name]
        fn(os.path.join(out, filename))
