"""Old-school comic parchment pages. Uneven aged paper, fibres, stains, faded halftone print,
and a few hand-inked elements printed into the paper (never a repeating pattern).
Each page: make_page(theme, W, H, shots) -> dict(img, ink, paper)
shots: list of (x0, y0, x1, y1) rects where the videos sit (elements go in the gaps between them).
"""
import math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

FONT_SFX = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'fonts', 'Anton-Regular.ttf')
FONT_CAP = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'fonts', 'Cardo-Italic.ttf')

def bgr(h):
    h = h.lstrip('#'); return np.array([int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)], np.float32)

THEMES = {
    'forest': dict(paper=bgr('d9cfa0'), dark=bgr('8e8a52'), ink=bgr('2a3518'), dot=bgr('4f6b2c')),
    'ice':    dict(paper=bgr('cfe0e6'), dark=bgr('7f9fb3'), ink=bgr('1a3048'), dot=bgr('3f78a6')),
    'royal':  dict(paper=bgr('d9b27a'), dark=bgr('8f4f2c'), ink=bgr('3b140e'), dot=bgr('9a2a22')),
    'greek':  dict(paper=bgr('e8dfcc'), dark=bgr('a0927a'), ink=bgr('232a4a'), dot=bgr('3f5fa8')),
    'temple': dict(paper=bgr('d1a66a'), dark=bgr('6e4220'), ink=bgr('2a1406'), dot=bgr('a5521c')),
    'galaxy': dict(paper=bgr('2b2a3f'), dark=bgr('121120'), ink=bgr('0a0912'), dot=bgr('5a4a8c')),
}

def fbm(H, W, rng, scales, weights):
    acc = np.zeros((H, W), np.float32)
    for s, w in zip(scales, weights):
        n = rng.random((H // s + 2, W // s + 2)).astype(np.float32)
        acc += cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC) * w
    acc -= acc.min(); acc /= acc.max() + 1e-6
    return acc

def parchment(theme, W, H, rng):
    T = THEMES[theme]
    blot = fbm(H, W, rng, [900, 400, 160, 60], [1.0, .7, .45, .25])
    grain = fbm(H, W, rng, [6, 3], [1, .6])
    tint = blot[:, :, None]
    img = T['paper'] * (1 - 0.32 * tint) + T['dark'] * 0.32 * tint
    img = img * (0.93 + 0.12 * grain[:, :, None])
    # fibres: short faint strokes in random directions
    fib = np.zeros((H, W), np.float32)
    for _ in range(int(W * H / 9000)):
        x, y = rng.integers(W), rng.integers(H); a = rng.random() * math.pi; L = rng.integers(8, 40)
        cv2.line(fib, (int(x), int(y)), (int(x + L * math.cos(a)), int(y + L * math.sin(a))), float(rng.uniform(.3, 1)), 1, cv2.LINE_AA)
    img *= (1 - 0.10 * fib[:, :, None])
    # a few stains with darker rims (tea/water marks), never evenly spaced
    for _ in range(int(rng.integers(3, 6))):
        cx, cy = rng.integers(W), rng.integers(H); r = int(rng.integers(120, 420))
        m = np.zeros((H, W), np.float32)
        cv2.circle(m, (int(cx), int(cy)), r, 1.0, -1, cv2.LINE_AA)
        m = cv2.GaussianBlur(m, (0, 0), r * 0.25)
        rim = np.clip(m * (1 - m) * 4, 0, 1)
        img *= (1 - (0.06 * m + 0.10 * rim)[:, :, None])
    # creases: one or two long faint folds
    for _ in range(int(rng.integers(1, 3))):
        p0 = (int(rng.integers(W)), 0); p1 = (int(rng.integers(W)), H)
        c = np.zeros((H, W), np.float32)
        cv2.line(c, p0, p1, 1.0, 3, cv2.LINE_AA)
        c = cv2.GaussianBlur(c, (0, 0), 2.5)
        cs = np.roll(c, 4, axis=1)
        img *= (1 - 0.18 * c[:, :, None]); img *= (1 + 0.10 * cs[:, :, None])
    # aged edges of the sheet
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    edge = np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy))
    img *= (0.72 + 0.28 * np.clip(edge / 260, 0, 1))[:, :, None]
    # faded halftone print in uneven patches (Ben-Day dots at 15 degrees)
    a = math.radians(15); sp = 15.0
    u = (xx * math.cos(a) + yy * math.sin(a)) / sp; v = (-xx * math.sin(a) + yy * math.cos(a)) / sp
    du, dv = u - np.round(u), v - np.round(v)
    d = np.sqrt(du * du + dv * dv)
    field = fbm(H, W, rng, [700, 300], [1, .5])
    rad = np.clip((field - 0.55) * 1.6, 0, 0.42)
    dots = (d < rad).astype(np.float32)
    dots = cv2.GaussianBlur(dots, (0, 0), 0.7) * (0.55 + 0.45 * grain)
    img = img * (1 - 0.22 * dots[:, :, None]) + T['dot'] * 0.22 * dots[:, :, None]
    return np.clip(img, 0, 255), xx, yy, grain

# ------------------------------------------------------------------ ink layer helpers
class Ink:
    """draw ink lines (mask) and flat colour fills (rgba) separately, then print them onto the paper"""
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.line = Image.new('L', (W, H), 0); self.dl = ImageDraw.Draw(self.line)
        self.fill = Image.new('RGBA', (W, H), (0, 0, 0, 0)); self.df = ImageDraw.Draw(self.fill)
        self.glow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); self.dg = ImageDraw.Draw(self.glow)

def print_ink(img, ink, theme, grain, rng, misreg=(4, 3), screen_glow=False):
    T = THEMES[theme]
    H, W = img.shape[:2]
    wear = np.clip(0.55 + 0.6 * grain, 0, 1)                     # ink drops out on rough paper
    if screen_glow:
        g = np.asarray(ink.glow).astype(np.float32)
        ga = (g[:, :, 3] / 255.0) * wear
        gc = g[:, :, 2::-1]
        scr = 255 - (255 - img) * (255 - gc) / 255.0
        img = img * (1 - ga[:, :, None]) + scr * ga[:, :, None]
    # colour fill: multiplied into the paper, slightly off-register from the line work
    f = np.asarray(ink.fill).astype(np.float32)
    f = np.roll(np.roll(f, misreg[1], 0), misreg[0], 1)
    fa = (f[:, :, 3] / 255.0) * wear * 0.85
    fc = f[:, :, 2::-1]                                           # RGB -> BGR
    img = img * (1 - fa[:, :, None]) + (img * fc / 255.0) * fa[:, :, None]
    l = np.asarray(ink.line).astype(np.float32) / 255.0
    l = cv2.GaussianBlur(l, (0, 0), 0.6) * wear * 0.92
    img = img * (1 - l[:, :, None]) + T['ink'] * l[:, :, None]
    return img

def bez(p0, p1, p2, p3, n=200):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)

def leaf(ink, x, y, ang, size, col):
    pts = []
    for k in range(24):
        s = k / 23
        w = math.sin(math.pi * s) * size * 0.38
        pts.append((s * size, w))
    for k in range(23, -1, -1):
        s = k / 23
        pts.append((s * size, -math.sin(math.pi * s) * size * 0.38 * 0.8))
    ca, sa = math.cos(ang), math.sin(ang)
    P = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
    ink.df.polygon(P, fill=col + (230,))
    ink.dl.line(P + [P[0]], fill=255, width=5)
    ink.dl.line([(x, y), (x + size * 0.85 * ca, y + size * 0.85 * sa)], fill=200, width=3)

def sfx_text(img_ink, text, x, y, size, angle, font=FONT_SFX, fill_col=None, outline=8):
    """hand-lettered comic word, rotated, onto the ink layers"""
    f = ImageFont.truetype(font, size)
    bw, bh = int(size * len(text) * 0.75 + 60), int(size * 1.6)
    lm = Image.new('L', (bw, bh), 0); d = ImageDraw.Draw(lm)
    d.text((30, 10), text, font=f, fill=255, stroke_width=outline, stroke_fill=255)
    inner = Image.new('L', (bw, bh), 0); di = ImageDraw.Draw(inner)
    di.text((30, 10), text, font=f, fill=255)
    lm = lm.rotate(angle, expand=True, resample=Image.BICUBIC); inner = inner.rotate(angle, expand=True, resample=Image.BICUBIC)
    ox, oy = int(x - lm.width / 2), int(y - lm.height / 2)
    # outline = ink line; inner = colour fill (or paper if no colour)
    edge = inner if outline == 0 else Image.fromarray(np.clip(np.asarray(lm).astype(np.int16) - np.asarray(inner).astype(np.int16), 0, 255).astype(np.uint8))
    img_ink.line.paste(edge, (ox, oy), edge)
    if fill_col is not None:
        col = Image.new('RGBA', inner.size, fill_col + (255,))
        img_ink.fill.paste(col, (ox, oy), inner)

# ------------------------------------------------------------------ themed elements
# Each element function draws around one "crossing": the gap the camera passes through when it slides
# diagonally from shot a to shot b. g: cx, cy (crossing centre), gy0/gy1 (gap band between rows),
# s (+1 if the slide goes left->right, -1 if right->left). E1 = empty page beside a (toward +s, above),
# E2 = empty page beside b (toward -s, below). Things go in E1/E2 near the crossing, where the camera looks.

def els_forest(ink, g, rng, word):
    cx, cy, s, gy0, gy1 = g['cx'], g['cy'], g['s'], g['gy0'], g['gy1']
    p = bez(np.array([cx + s * 260, cy - 1150.]), np.array([cx + s * 40, cy - 700.]), np.array([cx + s * 260, cy - 260.]), np.array([cx, cy]), 240)
    p2 = bez(np.array([cx, cy]), np.array([cx - s * 220, cy + 220.]), np.array([cx - s * 60, cy + 640.]), np.array([cx - s * 330, cy + 1150.]), 240)
    path = np.vstack([p, p2])
    ink.dl.line([tuple(q) for q in path], fill=255, width=11, joint='curve')
    ink.df.line([tuple(q) for q in path], fill=(92, 120, 52, 255), width=7)
    idx = np.sort(rng.choice(np.arange(20, len(path) - 10), size=15, replace=False))
    for k, i in enumerate(idx):
        x, y = path[i]; tang = path[min(i + 3, len(path) - 1)] - path[max(i - 3, 0)]
        a = math.atan2(tang[1], tang[0]) + (1 if k % 2 else -1) * rng.uniform(0.7, 1.3)
        leaf(ink, x, y, a, rng.uniform(55, 95), [(96, 140, 58), (120, 160, 70), (78, 118, 50)][rng.integers(3)])
    for (x, y, r) in [(cx + s * 120, cy - 520, 34), (cx - s * 160, cy + 700, 28)]:
        t = np.linspace(0, 4.5 * math.pi, 120); rr = r * (1 - t / (5 * math.pi))
        ink.dl.line([(x + rr[i] * math.cos(t[i]), y + rr[i] * math.sin(t[i])) for i in range(len(t))], fill=255, width=4)
    # a bush squatting on top of shot b, off to its outer side
    bx, by = cx + s * rng.uniform(380, 560), gy1 + 8
    blobs = sorted([(bx + rng.uniform(-170, 170), by - rng.uniform(20, 150), rng.uniform(70, 120)) for _ in range(9)], key=lambda b: b[1])
    for (x, y, r) in blobs: ink.df.ellipse([x - r, y - r, x + r, y + r], fill=(84, 126, 56, 255))
    for (x, y, r) in blobs: ink.dl.arc([x - r, y - r, x + r, y + r], 160, 380, fill=255, width=7)
    for _ in range(24):
        x = bx + rng.uniform(-150, 180); y = by - rng.uniform(0, 110); ink.dl.line([(x, y), (x + 26, y - 22)], fill=200, width=3)
    for _ in range(5):
        x = bx + rng.uniform(-160, 160); y = by - rng.uniform(40, 200)
        ink.df.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(190, 60, 50, 255)); ink.dl.ellipse([x - 9, y - 9, x + 9, y + 9], outline=255, width=3)
    sfx_text(ink, word, cx - s * 330, cy + 380, 92, -8 * s, fill_col=(236, 220, 140))

def els_ice(ink, g, rng, word):
    cx, cy, s, gy0, gy1 = g['cx'], g['cy'], g['s'], g['gy0'], g['gy1']
    # icicles off the bottom of shot a, bunched toward the crossing, uneven
    xs = list(cx - s * rng.uniform(90, 640, 8)) + [cx - s * 40]
    for x in xs:
        L = rng.uniform(110, 300) if abs(x - cx) > 220 else rng.uniform(90, 200); w = rng.uniform(20, 46); top = gy0 + 2
        P = [(x - w / 2, top), (x + w / 2, top), (x + w * 0.1, top + L), (x - w * 0.05, top + L + 6)]
        ink.df.polygon(P, fill=(196, 228, 246, 255)); ink.dl.line(P + [P[0]], fill=255, width=5)
        ink.dl.line([(x - w * 0.15, top + 10), (x - w * 0.02, top + L * 0.7)], fill=140, width=3)
        if rng.random() < .4:
            ink.df.ellipse([x - 6, top + L + 24, x + 6, top + L + 40], fill=(196, 228, 246, 255)); ink.dl.ellipse([x - 6, top + L + 24, x + 6, top + L + 40], outline=255, width=3)
    x0, x1 = sorted([cx - s * 700, cx + s * 30])
    ink.df.rounded_rectangle([x0, gy0 - 6, x1, gy0 + 22], 14, fill=(244, 248, 252, 255)); ink.dl.line([(x0, gy0 + 22), (x1, gy0 + 22)], fill=200, width=4)
    p = [(cx + s * 30, cy + 40)]
    for _ in range(9):
        x, y = p[-1]; a = rng.uniform(-1.3, -0.2) if s > 0 else rng.uniform(math.pi + 0.2, math.pi + 1.3); L = rng.uniform(40, 90)
        p.append((x + L * math.cos(a), y + L * math.sin(a)))
        if rng.random() < .45:
            b = a + rng.choice([-1, 1]) * rng.uniform(.6, 1.1); ink.dl.line([p[-1], (p[-1][0] + 50 * math.cos(b), p[-1][1] + 50 * math.sin(b))], fill=220, width=3)
    ink.dl.line(p, fill=255, width=4)
    for (x, y, sz) in [(cx - s * 260, cy + 330, 30), (cx + s * 420, cy - 380, 22)]:
        for k in range(6):
            a = math.pi * k / 3; ink.dl.line([(x, y), (x + sz * math.cos(a), y + sz * math.sin(a))], fill=230, width=3)
    sfx_text(ink, word, cx + s * 380, cy - 620, 110, 6 * s, fill_col=(212, 236, 250))

def els_royal(ink, g, rng, word):
    cx, cy, s, gy0, gy1 = g['cx'], g['cy'], g['s'], g['gy0'], g['gy1']
    x0, y0 = cx - s * 330, cy + 330; ang = math.radians(-14 * s)
    spikes = [(0, -40), (20, -150), (70, -70), (120, -175), (170, -70), (220, -150), (240, -40)]
    R = lambda P: [(x0 + px * math.cos(ang) - py * math.sin(ang), y0 + px * math.sin(ang) + py * math.cos(ang)) for px, py in P]
    ink.df.polygon(R(spikes + [(240, 0), (0, 0)]), fill=(222, 170, 60, 255))
    ink.dl.line(R(spikes) + R([(240, 0), (0, 0), (0, -40)]), fill=255, width=7); ink.dl.line(R([(0, -40), (240, -40)]), fill=255, width=5)
    for px in (20, 120, 220):
        q = R([(px, -150 if px != 120 else -175)])[0]
        ink.df.ellipse([q[0] - 13, q[1] - 13, q[0] + 13, q[1] + 13], fill=(180, 40, 50, 255)); ink.dl.ellipse([q[0] - 13, q[1] - 13, q[0] + 13, q[1] + 13], outline=255, width=4)
    # torn scroll in E1 just above the gap, carrying the chapter caption
    bx = cx + (40 if s > 0 else -680); by = gy0 - 170
    top = [(bx + i * 40, by + 8 * math.sin(i * .7)) for i in range(16)]
    bot = [(bx + i * 40 + 6, by + 96 + 8 * math.sin(i * .7 + .4)) for i in range(15, -1, -1)]
    torn = [(bx - 8 * rng.random(), by + 20 + k * 12) for k in range(6)]
    ink.df.polygon(top + bot + torn, fill=(240, 222, 170, 255)); ink.dl.line(top + bot + torn + [top[0]], fill=255, width=6)
    sfx_text(ink, g.get('chapter', 'Chapter I'), bx + 300, by + 48, 70, -3, font=FONT_CAP, outline=0)
    for _ in range(7):
        x = cx + rng.uniform(-420, 420); y = cy + rng.uniform(-600, 600); r = rng.uniform(6, 16)
        ink.df.polygon([(x, y - r), (x + r * .7, y), (x, y + r), (x - r * .7, y)], fill=(230, 180, 70, 255))
    sfx_text(ink, word, cx + s * 330, cy + 560, 88, 9 * s, fill_col=(240, 200, 90))

def els_galaxy(ink, g, rng, word):
    cx, cy, s = g['cx'], g['cy'], g['s']
    x, y = cx + s * 20, cy - 10
    for r, a in [(330, 50), (250, 80), (180, 120)]:
        ink.dg.ellipse([x - r, y - r * .55, x + r, y + r * .55], fill=(255, 150, 60, a))
    ink.dg.ellipse([x - 300, y - 62, x + 300, y + 62], fill=(255, 196, 100, 200))
    ink.dg.ellipse([x - 230, y - 40, x + 230, y + 40], fill=(255, 236, 180, 230))
    ink.dg.ellipse([x - 120, y - 120, x + 120, y + 120], fill=(255, 210, 150, 150))
    ink.df.ellipse([x - 96, y - 96, x + 96, y + 96], fill=(6, 5, 10, 255))
    ink.dl.ellipse([x - 300, y - 62, x + 300, y + 62], outline=255, width=6); ink.dl.ellipse([x - 112, y - 112, x + 112, y + 112], outline=255, width=5)
    for k in range(14):
        a = k / 14 * 2 * math.pi + rng.uniform(-.1, .1); r0 = rng.uniform(360, 470)
        ink.dl.line([(x + (r0 - j * 14) * math.cos(a + j * 0.05), y + (r0 - j * 14) * math.sin(a + j * 0.05) * .6) for j in range(10)], fill=170, width=3)
    px, py = cx + s * 420, cy - 650
    ink.dg.ellipse([px - 70, py - 70, px + 70, py + 70], fill=(120, 170, 255, 230)); ink.dl.ellipse([px - 70, py - 70, px + 70, py + 70], outline=255, width=5)
    ink.dl.arc([px - 140, py - 34, px + 140, py + 34], 200, 520, fill=255, width=5); ink.dg.arc([px - 140, py - 34, px + 140, py + 34], 200, 520, fill=(230, 210, 255, 220), width=10)
    for _ in range(22):
        sx = cx + rng.uniform(-750, 750); sy = cy + rng.uniform(-1300, 1300); sz = rng.uniform(8, 22)
        ink.dg.line([(sx - sz, sy), (sx + sz, sy)], fill=(255, 255, 240, 230), width=3); ink.dg.line([(sx, sy - sz), (sx, sy + sz)], fill=(255, 255, 240, 230), width=3)
    sfx_text(ink, word, cx - s * 380, cy + 520, 96, -6 * s, fill_col=(200, 170, 255))

ELEMENTS = dict(forest=els_forest, ice=els_ice, royal=els_royal, galaxy=els_galaxy, greek=els_royal, temple=els_royal)
WORDS = dict(forest=['snap!', 'rustle', 'crk!'], ice=['KRRK', 'tink!', 'brrr'], royal=['TA-DAA!', 'hmph!', 'ahem'], galaxy=['VWOOOM', 'fwoosh', 'zzzt'], greek=['THWACK!', 'clang'], temple=['zzz...', 'thud'])

def make_page(theme, W, H, crossings, seed=0, chapter=None, words=None):
    """crossings: list of dict(cx, cy, s, gy0, gy1) between consecutive shots on this page"""
    rng = np.random.default_rng(seed)
    img, xx, yy, grain = parchment(theme, W, H, rng)
    ink = Ink(W, H)
    wl = words or WORDS[theme]
    for k, g in enumerate(crossings):
        g = dict(g); g['chapter'] = chapter or 'Chapter I'
        ELEMENTS[theme](ink, g, rng, wl[k % len(wl)])
    img = print_ink(img, ink, theme, grain, rng, screen_glow=True)
    T = THEMES[theme]
    return dict(img=np.clip(img, 0, 255).astype(np.uint8), ink=tuple(int(c) for c in T['ink']), paper=tuple(int(c) for c in T['paper']))
