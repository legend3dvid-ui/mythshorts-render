"""Biggest Eaters compositor / driver.
  python make5.py grid "[0,3,5]" [--w 270 --h 480]     -> grid.jpg (3 frames per shot: start/mid/end)
  python make5.py still 1.0,8.2 [--w --h]                -> still_T.jpg
  python make5.py shots a b [--w --h --fps]              -> renders/shot_XX.mp4
  python make5.py all [--w --h --fps]                    -> every missing shot, thumbnail, final video
  python make5.py final                                  -> concat + audio -> final video
Everything is written inside the project folder given by --proj (default: this folder).
"""
import sys, os, math, json, subprocess, time
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
args = sys.argv[1:]
def opt(name, d):
    if name in args: i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return type(d)(v)
    return d
_P = opt('--proj', HERE)
sys.path.insert(0, os.path.abspath(_P))
import story_eat as story
from kit5 import project, clamp, ease, eo
args.extend(['--proj', _P])
W = opt('--w', 1080); H = opt('--h', 1920); FPS = opt('--fps', 60)
SS = opt('--ss', 2) if (getattr(story, 'HQ', False) or os.environ.get('HQ') == '1') else 1      # extra resolution that is shrunk away: smooth edges
HQ = SS >= 1 and (getattr(story, 'HQ', False) or os.environ.get('HQ') == '1')
if HQ: os.environ['HQ'] = '1'
RW, RH = W * SS, H * SS
PROJ = opt('--proj', HERE)
RENDERER = opt('--renderer', os.path.join(HERE, 'render5.exe' if os.name == 'nt' else 'render5'))
FONTS = os.path.join(HERE, 'fonts')
OUTDIR = os.path.join(PROJ, 'renders'); os.makedirs(OUTDIR, exist_ok=True)
VIDEO_NAME = getattr(story, 'VIDEO_NAME', 'Biggest Eaters in Mythology')

# ---------------------------------------------------------------- words / captions
FIX = {'chronos': 'Kronos', 'baku': 'Bakunawa,', "na'a": '', "'a": '', 'na': '', 'wa,': '', 'wa': '', 'skol,': 'Sköll', 'skol': 'Sköll', 'chased': 'chase', 'legends.': 'legends.'}
def load_words():
    p = os.path.join(PROJ, 'voice', 'vo_words.json')
    if not os.path.exists(p): p = os.path.join(HERE, 'vo_words.json')
    data = json.load(open(p, encoding='utf-8'))
    out = []
    for s in data:
        for w in s['words']:
            raw = w['word'].strip(); k = raw.lower()
            if k in FIX: raw = FIX[k]
            if not raw: continue
            out.append([w['start'], w['end'], raw])
    return out
FIX.update({k.lower(): v for k, v in getattr(story, 'FIX', {}).items()})
WORDS = load_words()
GROUPS = []
if getattr(story, 'CAST_LOOK', False):            # up to 3 words, never across the end of a sentence or a pause
    g = []
    for i, w in enumerate(WORDS):
        g.append(w); last = i + 1 == len(WORDS)
        if len(g) == 3 or last or w[2].rstrip()[-1] in '.?!,' or WORDS[i + 1][0] - w[1] > .3 or WORDS[i + 1][2].strip().lower() in ('and', 'so', 'while'): GROUPS.append((g[0][0], g[-1][1], g)); g = []
else:
  for i in range(0, len(WORDS), 3):
    g = WORDS[i:i + 3]
    GROUPS.append((g[0][0], g[-1][1], g))

_fc = {}
def font(name, size):
    k = (name, size)
    if k not in _fc:
        path = os.path.join(FONTS, name)
        f = ImageFont.truetype(path, size)
        if 'Montserrat' in name:
            try: f.set_variation_by_axes([800])
            except Exception: pass
        _fc[k] = f
    return _fc[k]

def draw_caption(d, T):
    cur = None
    if any(b0 <= T < b1 for b0, b1 in getattr(story, 'NO_CAPTION', ())): return
    for gi, (a, b, g) in enumerate(GROUPS):
        nxt = GROUPS[gi + 1][0] if gi + 1 < len(GROUPS) else b + 0.4
        if a - 0.05 <= T < max(b + 0.25, min(nxt, b + 0.6)): cur = g
    if not cur: return
    words = [w[2].upper().strip(',.') for w in cur]
    size = int(W * (0.082 if getattr(story, 'CAST_LOOK', False) else 0.068))
    while True:
        f = font('Montserrat[wght].ttf', size)
        sp = d.textlength(' ', font=f)
        widths = [d.textlength(w, font=f) for w in words]
        if sum(widths) + sp * (len(words) - 1) <= W * 0.9 or size < W * 0.04: break
        size = int(size * 0.92)
    x = (W - (sum(widths) + sp * (len(words) - 1))) / 2; y = H * getattr(story, 'CAPTION_Y', 0.70)
    for (a, b, _), w, wd in zip(cur, words, widths):
        active = a - 0.03 <= T < b + 0.08
        col = (255, 214, 40) if active else (255, 255, 255)
        Y = getattr(story, 'YELLOW', None)
        if Y is not None: col = (255, 214, 40) if w.lower().strip('.,!?') in Y else (255, 255, 255)
        yy = y - (H * 0.006 if active else 0)
        d.text((x, yy), w, font=f, fill=col, stroke_width=max(3, int(W * 0.008)), stroke_fill=(0, 0, 0), anchor='lm')
        x += wd + sp

def draw_center(d, text, y, size, fill=(255, 255, 255), alpha=1.0, name='Anton-Regular.ttf'):
    f = font(name, int(size))
    d.text((W / 2, y), text, font=f, fill=fill, stroke_width=max(3, int(size * 0.09)), stroke_fill=(0, 0, 0), anchor='mm')

# ---------------------------------------------------------------- mango picture for the thought bubble
_mango = None
def mango_img(sz):
    global _mango
    if _mango is not None and _mango.size[0] == sz: return _mango
    for nm in ('mango.png', 'mango.jpg'):
        p = os.path.join(PROJ, nm)
        if os.path.exists(p):
            im = Image.open(p).convert('RGBA'); im.thumbnail((sz, sz)); _mango = im; return im
    S = sz * 4
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # body: layered ellipses = soft gradient (red-orange -> yellow)
    for k in range(40):
        t = k / 39
        c = (int(255), int(70 + 150 * t), int(20 + 30 * t), 255)
        r = 1 - t * 0.55
        cx, cy = S * (0.5 - 0.06 * t), S * (0.56 - 0.07 * t)
        d.ellipse([cx - S * 0.34 * r, cy - S * 0.4 * r, cx + S * 0.3 * r, cy + S * 0.36 * r], fill=c)
    d.ellipse([S * 0.3, S * 0.3, S * 0.42, S * 0.44], fill=(255, 250, 220, 200))      # shine
    d.line([S * 0.5, S * 0.2, S * 0.55, S * 0.08], fill=(90, 60, 20, 255), width=int(S * 0.04))  # stem
    d.ellipse([S * 0.54, S * 0.04, S * 0.86, S * 0.2], fill=(40, 160, 40, 255))      # leaf
    d.line([S * 0.56, S * 0.13, S * 0.84, S * 0.1], fill=(20, 110, 20, 255), width=int(S * 0.012))
    _mango = im.resize((sz, sz), Image.LANCZOS)
    return _mango

def draw_bubble(img, xy, k):
    """thought bubble above-right of xy (screen px), k = 0..1 pop-in"""
    x, y = xy
    s = W * 0.2 * eo(k)
    if s < 4: return img
    ov = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    bx, by = x + W * 0.13, y - H * 0.16
    for i, r in enumerate([0.016, 0.026, 0.038]):
        cx, cy = x + W * (0.03 + 0.035 * i), y - H * (0.03 + 0.035 * i)
        rr = W * r * eo(k)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(255, 255, 255, 245), outline=(0, 0, 0, 255), width=4)
    # cloud-shaped bubble
    for (ox, oy, rr) in [(0, 0, 1.0), (-0.55, 0.1, 0.62), (0.55, 0.1, 0.62), (-0.3, -0.45, 0.6), (0.32, -0.42, 0.62), (0, 0.45, 0.6)]:
        R = s * 0.55 * rr
        d.ellipse([bx + ox * s - R - 3, by + oy * s - R - 3, bx + ox * s + R + 3, by + oy * s + R + 3], fill=(0, 0, 0, 255))
    for (ox, oy, rr) in [(0, 0, 1.0), (-0.55, 0.1, 0.62), (0.55, 0.1, 0.62), (-0.3, -0.45, 0.6), (0.32, -0.42, 0.62), (0, 0.45, 0.6)]:
        R = s * 0.55 * rr
        d.ellipse([bx + ox * s - R, by + oy * s - R, bx + ox * s + R, by + oy * s + R], fill=(255, 255, 255, 250))
    m = mango_img(max(8, int(s * 0.95)))
    ov.alpha_composite(m, (int(bx - m.size[0] / 2), int(by - m.size[1] / 2 + s * 0.05)))
    img = img.convert('RGBA'); img.alpha_composite(ov); return img.convert('RGB')

# ---------------------------------------------------------------- overlays
def bolt_points(p0, p1, seed, n=14):
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(n + 1):
        t = i / n
        x = p0[0] + (p1[0] - p0[0]) * t; y = p0[1] + (p1[1] - p0[1]) * t
        if 0 < i < n: x += rng.normal() * W * 0.025; y += rng.normal() * W * 0.01
        pts.append((int(x), int(y)))
    return pts

def overlays(img, d, T, sh, u):
    """img: BGR uint8 numpy -> returns BGR numpy"""
    cam, tgt, fov = d['cam'], d['tgt'], d['fov']
    out = img
    # lightning bolt
    if 'bolt' in d:
        a, b, t0, t1 = d['bolt']
        if t0 <= T <= t1:
            p0 = project(a, cam, tgt, fov, W, H); p1 = project(b, cam, tgt, fov, W, H)
            if p0 and p1:
                lay = np.zeros_like(out)
                pts = bolt_points(p0, p1, int(T * 30))
                for k in range(len(pts) - 1):
                    cv2.line(lay, pts[k], pts[k + 1], (255, 230, 200), max(2, W // 90), cv2.LINE_AA)
                glow = cv2.GaussianBlur(lay, (0, 0), W / 60)
                out = cv2.add(out, cv2.add(lay, cv2.addWeighted(glow, 2.5, glow, 0, 0)))
    # sound rings for pots
    if 'rings' in d:
        lay = np.zeros_like(out)
        for (pt, ph) in d['rings']:
            p = project(pt, cam, tgt, fov, W, H)
            if not p: continue
            for k in range(3):
                f = ((T * 2.2 + ph + k / 3) % 1.0)
                r = int(W * (0.02 + 0.09 * f)); a = (1 - f)
                cv2.circle(lay, (int(p[0]), int(p[1])), r, (int(60 * a), int(220 * a), int(255 * a)), max(2, W // 200), cv2.LINE_AA)
        out = cv2.add(out, lay)
    # galaxy spiral particles flowing into a point
    if 'spiral' in d:
        pt, amt = d['spiral']
        c = project(pt, cam, tgt, fov, W, H)
        if c and amt > 0.01:
            lay = np.zeros_like(out)
            rng = np.random.default_rng(7)
            N = 900
            base = rng.random(N); ang0 = rng.random(N) * 6.283; col = rng.integers(0, 4, N)
            pal = [(255, 200, 120), (255, 150, 220), (120, 220, 255), (200, 255, 255)]
            for i in range(N):
                f = (base[i] + T * 0.35) % 1.0
                r = (1 - f) ** 1.3 * W * 0.9
                a = ang0[i] + (1 - f) * 7.0
                x = c[0] + r * math.cos(a); y = c[1] + r * math.sin(a) * 0.75
                if -20 < x < W + 20 and -20 < y < H + 20:
                    sz = max(1, int(W / 300 * (0.6 + 1.2 * (1 - f))))
                    cc = pal[col[i]]; k = amt * min(1.0, f * 4)
                    cv2.circle(lay, (int(x), int(y)), sz, (int(cc[0] * k), int(cc[1] * k), int(cc[2] * k)), -1, cv2.LINE_AA)
            g = cv2.GaussianBlur(lay, (0, 0), W / 200)
            out = cv2.add(out, cv2.add(lay, g))
            core = np.zeros_like(out)
            cv2.circle(core, (int(c[0]), int(c[1])), int(W * 0.05 * amt), (120, 220, 255), -1)
            out = cv2.add(out, cv2.GaussianBlur(core, (0, 0), W / 25))
    if d.get('lines'):                              # speed lines at the sides, redrawn 30 times a second
        rng = np.random.default_rng(int(T * 30) + 5); ov = out.copy()
        for _ in range(14):
            x = int(rng.integers(0, W))
            if W * .25 < x < W * .75: continue
            y = int(rng.integers(-H // 5, H)); cv2.line(ov, (x, y), (x, y + int(rng.integers(H // 6, H * 3 // 7))), (255, 255, 255), max(1, int(rng.integers(1, 5) * W / 720)), cv2.LINE_AA)
        out = cv2.addWeighted(ov, .55, out, .45, 0)
    # fade to black
    if d.get('fade', 0) > 0:
        out = cv2.convertScaleAbs(out, alpha=1 - d['fade'])
    # flashes
    for (tf, dur) in d.get('flash', []):
        if tf <= T <= tf + dur:
            k = 1 - (T - tf) / dur
            out = cv2.addWeighted(out, 1 - 0.85 * k, np.full_like(out, 255), 0.85 * k, 0)
    # ---- text layer (PIL, RGB)
    im = Image.fromarray(out[:, :, ::-1]); dr = ImageDraw.Draw(im)
    if 'bubble' in d:
        pos, t0, t1 = d['bubble']
        if t0 <= T <= t1:
            p = project((pos[0], pos[1] + 0.85, pos[2]), cam, tgt, fov, W, H)
            if p:
                k = clamp((T - t0) / 0.25) * (1 - clamp((T - (t1 - 0.2)) / 0.2))
                im = draw_bubble(im, p, k); dr = ImageDraw.Draw(im)
    if 'title' in d:
        rank, name, origin = d['title']
        a = T - sh.t0
        if a < 2.2:
            k = eo(a / 0.25)
            sz = W * 0.17 * (0.7 + 0.3 * k)
            if rank: draw_center(dr, rank, H * 0.105, sz, fill=(255, 214, 40))
            if name: draw_center(dr, name, H * 0.175, W * 0.1 * (0.8 + 0.2 * k))
            if origin: draw_center(dr, origin, H * 0.222, W * 0.045, fill=(200, 230, 255), name='Montserrat[wght].ttf')
    for (txt, y, t0, t1) in d.get('text', []):
        if t0 <= T <= t1:
            k = eo((T - t0) / 0.2)
            draw_center(dr, txt, H * y, W * 0.11 * (0.75 + 0.25 * k), fill=(255, 255, 255))
    for (txt, t0, t1, y, *sz) in d.get('big', []):
        if t0 <= T <= t1:
            a = T - t0; k = 1 + .55 * math.exp(-a * 16) * math.cos(a * 40)
            draw_center(dr, txt, H * y + W * .012 * math.sin(a * 70) * math.exp(-a * 5), W * (sz[0] if sz else 0.3) * k, fill=(255, 214, 40))
    for (txt, pt, t0, t1) in d.get('labels', []):
        if t0 <= T <= t1:
            p = project(pt, cam, tgt, fov, W, H)
            if p:
                f = font('Anton-Regular.ttf', int(W * 0.06))
                dr.text(p, txt, font=f, fill=(255, 214, 40), stroke_width=4, stroke_fill=(0, 0, 0), anchor='mm')
    if 'ruler' in d:
        k = d['ruler']
        x = W * 0.06; top = H * 0.12; bot = H * 0.62
        dr.line([(x, top), (x, bot)], fill=(200, 180, 255), width=max(2, W // 300))
        labels = ['1 m', '10 m', '1 km', '1,000 km', 'SUN SIZE', '∞ UNIVERSE']
        for i, lb in enumerate(labels):
            yy = bot - (bot - top) * i / (len(labels) - 1)
            vis = clamp(k * 1.25 * len(labels) - i)
            if vis <= 0: continue
            dr.line([(x - 10, yy), (x + 18, yy)], fill=(200, 180, 255), width=3)
            dr.text((x + 26, yy), lb, font=font('Montserrat[wght].ttf', int(W * 0.03)), fill=(230, 220, 255), stroke_width=2, stroke_fill=(0, 0, 0), anchor='lm')
    if 'checklist' in d:
        f = font('Anton-Regular.ttf', int(W * 0.075))
        shown = [c for c in d['checklist'] if T >= c[1]]
        for i, (txt, t0, ok) in enumerate(shown):
            k = eo((T - t0) / 0.15)
            y = H * (0.26 + 0.062 * i); x = W * 0.12
            col = (90, 230, 90) if ok else (255, 70, 70)
            dr.text((x + W * 0.1, y), txt, font=f, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0), anchor='lm')
            r = W * 0.03 * (0.6 + 0.4 * k); lw = max(4, W // 110)
            if ok: dr.line([(x - r, y), (x - r * 0.2, y + r * 0.8), (x + r, y - r * 0.9)], fill=col, width=lw)
            else: dr.line([(x - r, y - r), (x + r, y + r)], fill=col, width=lw); dr.line([(x - r, y + r), (x + r, y - r)], fill=col, width=lw)
    if not getattr(story, 'CAPTIONS_ON_TOP', False): draw_caption(dr, T)
    return np.ascontiguousarray(np.array(im)[:, :, ::-1])

# ---------------------------------------------------------------- grade
VIG = None
def vignette():
    global VIG
    if VIG is None or VIG.shape[:2] != (H, W):
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
        VIG = np.clip(1.0 - 0.28 * np.clip(r - 0.55, 0, None) ** 1.5, 0, 1)[..., None]
    return VIG
LUT = None
def ink_outline(img, depth):
    """dark cartoon outlines where depth jumps (silhouettes, overlaps, contacts); width ~3 px at 1080p"""
    d = depth.astype(np.float32)
    gx = cv2.Sobel(d, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(d, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    edge = (mag > 9.0).astype(np.uint8) * 255
    k = max(1, int(round(W / 1080 * 2)))
    edge = cv2.dilate(edge, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1)))
    edge = cv2.GaussianBlur(edge, (0, 0), 0.6 * k)
    a = edge.astype(np.float32)[:, :, None] / 255.0
    ink = (img.astype(np.float32) * 0.18)            # tinted by the darkest version of the colour underneath
    return (img.astype(np.float32) * (1 - a * 0.92) + ink * a * 0.92).astype(np.uint8)

def cast_look(rgb, gl, depth, near):
    """look of references/falling-king: deep colour, heavy plum line on the actors (closer than `near` metres), thin line behind"""
    img = cv2.addWeighted(rgb, 1, cv2.GaussianBlur(gl, (0, 0), W / 45), .5, 0).astype(np.float32) / 255
    img = cv2.pow(img, 1.5); g = img.mean(2, keepdims=True); img = np.clip(g + (img - g) * 1.5, 0, 1)
    r = W / 720.0
    d = cv2.GaussianBlur(depth.astype(np.float32), (0, 0), .8 * r)
    e = cv2.magnitude(cv2.Sobel(d, cv2.CV_32F, 1, 0), cv2.Sobel(d, cv2.CV_32F, 0, 1)) * r
    nv = math.log(1 + near) / math.log(61) * 255
    ed = (e > 16).astype(np.uint8); k = max(2, int(round(3.0 * r)))
    a = cv2.dilate((ed & (d < nv)).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))).astype(np.float32) * .95
    b = (ed & (d < nv + 45)).astype(np.float32) * .5
    m = cv2.GaussianBlur(np.maximum(a, b), (0, 0), .7 * r)[..., None]
    return ((img * (1 - m) + m * np.array([.16, .05, .09], np.float32)) * 255).astype(np.uint8)

def hq_look(rgb, gl, depth, near):
    """runs at SS times the output size, then shrinks: smooth edges, smooth ink line, soft background, bloom"""
    h, w = rgb.shape[:2]; r = w / 1080.0
    img = rgb.astype(np.float32) / 255
    fl = (gl[..., 0] == 1) & (gl[..., 1] == 0) & (gl[..., 2] == 0)                                  # grass and flowers take the depth of what is behind them
    if fl.any():
        depth = depth.copy(); depth[fl] = 0; kk = int(24 * r) | 1
        for _ in range(12):
            hole = fl & (depth == 0)
            if not hole.any(): break
            dl = cv2.dilate(depth, np.ones((kk, kk), np.uint8)); depth[hole] = dl[hole]
    d = cv2.GaussianBlur(depth.astype(np.float32), (0, 0), .7 * r)
    nv = math.log(1 + near) / math.log(61) * 255
    far = cv2.GaussianBlur(np.clip((d - nv - 6) / 40, 0, 1), (0, 0), 1.5 * r)[..., None]          # lens blur grows behind the actors
    small = cv2.resize(img, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    img = img * (1 - far) + cv2.resize(cv2.GaussianBlur(small, (0, 0), 1.6 * r), (w, h), interpolation=cv2.INTER_LINEAR) * far
    e = cv2.magnitude(cv2.Sobel(d, cv2.CV_32F, 1, 0), cv2.Sobel(d, cv2.CV_32F, 0, 1)) * r
    ed = np.clip((e - 12) / 10, 0, 1); k = max(2, int(round(3.2 * r))); K = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    dn = cv2.erode(d, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1)))      # an edge belongs to the nearer thing
    m = np.maximum(cv2.dilate(ed * np.clip((nv + 4 - dn) / 8, 0, 1), K) * .92, ed * (dn < nv + 30) * .35)
    gr = fl | ((gl[..., 1] == 1) & (gl[..., 0] == 0) & (gl[..., 2] == 0))
    if gr.any(): m = m * cv2.dilate((~gr).astype(np.uint8), np.ones((2 * k + 3, 2 * k + 3), np.uint8))          # ink only beside characters and things
    m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8 * r)[..., None]
    img = img * (1 - m) + m * np.array([.13, .05, .08], np.float32)
    img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
    b = cv2.resize(np.clip(img - .82, 0, 1), (W // 4, H // 4), interpolation=cv2.INTER_AREA) + .35 * cv2.resize(gl, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    img = img + .30 * cv2.resize(cv2.GaussianBlur(b, (0, 0), W / 90), (W, H), interpolation=cv2.INTER_LINEAR)
    g = img.mean(2, keepdims=True); img = np.clip(g + (img - g) * 1.28, 0, 1) ** 1.22
    img = np.clip(img + .22 * (img - .45) * (1 - np.abs(2 * img - 1)), 0, 1)                      # gentle contrast curve
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); v = 1 - .26 * np.clip(np.hypot((xx - W / 2) / W, (yy - H * .46) / H * 1.15) - .32, 0, 1) / .45
    return (img * v[..., None] * 255).clip(0, 255).astype(np.uint8)

def grade(rgb, gl, depth=None, near=7.0):
    if HQ: return hq_look(rgb, gl, depth, near)
    global LUT
    if getattr(story, 'CAST_LOOK', False) and depth is not None: return cast_look(rgb, gl, depth, near)
    if LUT is None:
        x = np.arange(256) / 255.0
        y = x * x * (3 - 2 * x) * 0.35 + x * 0.65
        LUT = np.clip(y * 255, 0, 255).astype(np.uint8)
    img = cv2.add(rgb, cv2.GaussianBlur(gl, (0, 0), W / 45))
    img = cv2.add(img, cv2.GaussianBlur(gl, (0, 0), W / 14))
    img = cv2.LUT(img, LUT)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    hsv[..., 1] = cv2.convertScaleAbs(hsv[..., 1], alpha=1.22)
    img = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    img = (img.astype(np.float32) * vignette()).astype(np.uint8)
    if depth is not None and getattr(story, 'OUTLINES', False): img = ink_outline(img, depth)
    return img

def shake(d, T):
    a = d.get('shake', 0)
    if a <= 0: return d
    cam = np.array(d['cam'], float); tgt = np.array(d['tgt'], float)
    off = np.array([math.sin(T * 91), math.sin(T * 73 + 1), 0]) * 0.06 * a
    d = dict(d); d['cam'] = tuple(cam + off); d['tgt'] = tuple(tgt + off * 0.5); return d

# ---------------------------------------------------------------- rendering
def specs_for(times):
    out = []
    for T in times:
        si = story.shot_at(T); sh = story.SHOTS[si]
        u = (T - sh.t0) / (sh.t1 - sh.t0)
        d = shake(sh.fn(T, u), T)
        from kit5 import frame
        line = frame(RW, RH, d['cam'], d['tgt'], d['fov'], d['scene'], T, d['sp'], d['objs'])
        out.append((T, si, sh, u, d, line))
    return out

def run_renderer(lines, on_frame):
    p = subprocess.Popen([RENDERER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
    import threading
    def feed():
        for l in lines: p.stdin.write((l + '\n').encode())
        p.stdin.close()
    th = threading.Thread(target=feed, daemon=True); th.start()
    fs = RW * RH * 7
    for i in range(len(lines)):
        buf = bytearray()
        while len(buf) < fs:
            chunk = p.stdout.read(fs - len(buf))
            if not chunk: raise RuntimeError('renderer stopped early')
            buf += chunk
        rgb = np.frombuffer(bytes(buf[:RW * RH * 3]), np.uint8).reshape(RH, RW, 3)[:, :, ::-1]
        gl = np.frombuffer(bytes(buf[RW * RH * 3:RW * RH * 6]), np.uint8).reshape(RH, RW, 3)[:, :, ::-1]
        dep = np.frombuffer(bytes(buf[RW * RH * 6:RW * RH * 7]), np.uint8).reshape(RH, RW)
        on_frame(i, np.ascontiguousarray(rgb), np.ascontiguousarray(gl), dep)
    p.wait()

def composite_specs(specs):
    imgs = []
    def cb(i, rgb, gl, dep=None):
        T, si, sh, u, d, _ = specs[i]
        imgs.append(overlays(grade(rgb, gl, dep, d.get('near', 7.0)), d, T, sh, u))
    run_renderer([s[5] for s in specs], cb)
    return imgs

def frame_times(si):
    sh = story.SHOTS[si]
    k0 = int(math.ceil(sh.t0 * FPS - 1e-6)); k1 = int(math.ceil(sh.t1 * FPS - 1e-6))
    return [k / FPS for k in range(k0, k1)]

PIECE = 40       # frames per piece: every GitHub job stays far below the 6 hour limit
def pieces(shots=None):
    return [(si, a) for si in (shots if shots is not None else range(len(story.SHOTS))) for a in range(0, len(frame_times(si)), PIECE)]

def render_shot(si, a=None):
    times = frame_times(si); name = f'shot_{si:02d}'
    if a is not None: times = times[a:a + PIECE]; name = f'piece_{si:02d}_{a:04d}'
    specs = specs_for(times)
    out = os.path.join(OUTDIR, name + '.mp4'); tmp = os.path.join(OUTDIR, name + '.part.mp4')
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'slow' if HQ else 'medium', '-crf', '16' if HQ else '19', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    t0 = time.time()
    def cb(i, rgb, gl, dep=None):
        T, s_i, sh, u, d, _ = specs[i]
        ff.stdin.write(overlays(grade(rgb, gl, dep, d.get('near', 7.0)), d, T, sh, u).tobytes())
        if i % 30 == 0: print(f'   shot {si:02d}  frame {i + 1}/{len(specs)}  ({time.time() - t0:.0f}s)', flush=True)
    run_renderer([s[5] for s in specs], cb)
    ff.stdin.close(); ff.wait()
    if ff.returncode != 0: raise RuntimeError('ffmpeg failed')
    os.replace(tmp, out)

def final():
    lst = os.path.join(OUTDIR, 'list.txt')
    with open(lst, 'w') as f:
        got = sorted(x for x in os.listdir(OUTDIR) if x.startswith('piece_') and x.endswith('.mp4'))
        want = [f'piece_{si:02d}_{a:04d}.mp4' for si, a in pieces()]
        if got and '--partial' not in sys.argv and got != want: raise SystemExit(f'missing pieces: {sorted(set(want) - set(got))}')
        for x in got or [f'shot_{si:02d}.mp4' for si in range(len(story.SHOTS))]: f.write(f"file '{x}'\n")
    vid = os.path.join(OUTDIR, 'video_only.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', vid], check=True)
    mix = os.path.join(PROJ, 'mix.wav')
    if not os.path.exists(mix): mix = os.path.join(HERE, 'mix.wav')
    out = os.path.join(PROJ, VIDEO_NAME + '.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', vid, '-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k',
                    '-shortest', out], check=True)
    if getattr(story, 'PAGES', None):          # comic-page version replaces the plain cut (captions are drawn there)
        subprocess.run([sys.executable, os.path.join(HERE, 'compose_pages.py'), OUTDIR, mix, out + '.pages.mp4', '--story', PROJ], check=True)
        os.replace(out + '.pages.mp4', out)
    print('wrote', out)

def thumbnail():
    specs = specs_for([getattr(story, 'THUMB', (0, 0, 1.4))[2]])
    T, si, sh, u, d, line = specs[0]
    imgs = []
    run_renderer([line], lambda i, rgb, gl, dep=None: imgs.append(grade(rgb, gl, dep, d.get('near', 7.0))))
    im = Image.fromarray(imgs[0][:, :, ::-1]); dr = ImageDraw.Draw(im)
    (l1, l2), l3, _ = getattr(story, 'THUMB', (('BIGGEST EATERS', 'IN MYTHOLOGY'), '#1 ATE THE UNIVERSE', 1.4))
    draw_center(dr, l1, H * 0.1, W * 0.12, fill=(255, 255, 255))
    draw_center(dr, l2, H * 0.17, W * 0.09, fill=(255, 214, 40))
    draw_center(dr, l3, H * 0.84, W * 0.085, fill=(255, 255, 255))
    p = os.path.join(PROJ, 'Thumbnail - ' + VIDEO_NAME + '.jpg'); im.save(p, quality=95); print('wrote', p)

if __name__ == '__main__':
    cmd = args[0]
    if cmd == 'grid':
        sel = eval(args[1]) if len(args) > 1 else range(len(story.SHOTS))
        times = []
        for si in sel:
            sh = story.SHOTS[si]
            for f in (0.08, 0.5, 0.92): times.append(sh.t0 + (sh.t1 - sh.t0) * f)
        imgs = composite_specs(specs_for(times))
        rows = []
        for r in range(0, len(imgs), 9):
            row = imgs[r:r + 9]; row += [np.zeros_like(imgs[0])] * (9 - len(row))
            rows.append(np.hstack(row))
        g = np.vstack(rows)
        for i, T in enumerate(times):
            r, c = divmod(i, 9)
            cv2.putText(g, f'{story.shot_at(T)}:{T:.1f}', (c * W + 4, r * H + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)
        cv2.imwrite(os.path.join(HERE, 'grid.jpg'), g)
    elif cmd == 'still':
        ts = [float(x) for x in args[1].split(',')]
        for T, im in zip(ts, composite_specs(specs_for(ts))): cv2.imwrite(os.path.join(HERE, f'still_{T:06.2f}.jpg'), im)
    elif cmd == 'shots':
        a, b = int(args[1]), int(args[2])
        for si in range(a, b + 1): render_shot(si)
    elif cmd == 'pieces':                      # list the pieces, optionally only for some shots: pieces 0,1
        sel = [int(x) for x in args[1].split(',')] if len(args) > 1 and args[1] else None
        import json; print(json.dumps([f'{si}:{a}' for si, a in pieces(sel)]))
    elif cmd == 'piece':
        si, a = args[1].split(':'); render_shot(int(si), int(a))
    elif cmd == 'all':
        t0 = time.time()
        for si in range(len(story.SHOTS)):
            if os.path.exists(os.path.join(OUTDIR, f'shot_{si:02d}.mp4')):
                print(f'shot {si:02d} already done, skipping'); continue
            print(f'== shot {si + 1}/{len(story.SHOTS)}  ({(time.time() - t0) / 60:.0f} min so far)', flush=True)
            render_shot(si)
        thumbnail(); final()
    elif cmd == 'final': final()
    elif cmd == 'thumb': thumbnail()
