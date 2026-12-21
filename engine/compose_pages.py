"""Comic-page compositor: puts finished shot clips onto themed parchment pages.
Within a section every cut is a diagonal slide across the page; between sections the page tears upward;
into the final section it rips diagonally. Timing and audio stay exactly as in the original cut.

python3 compose_pages.py <shots_dir> <mix.wav> <out.mp4>   (sections configured below or via SECTIONS)
"""
import sys, math, subprocess, wave, time
import numpy as np, cv2
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import pages

W, H, FPS = 1080, 1920, 60
PW, PH = 1080, 1920
GUT, MAR = 300, 360
M_ = 70
Z = 1 / 0.94                      # camera always at this distance: shot fills 94% of the width
SLIDE_H, TEAR_H, RIP_H = 20, 19, 19

# ------------------------------------------------------------------ project config (Loopholes)
SHOT_FRAMES = [(0, 155), (155, 297), (297, 525), (525, 753), (753, 931), (931, 1150), (1150, 1388), (1388, 1552),
               (1552, 1721), (1721, 1907), (1907, 2120), (2120, 2266), (2266, 2736), (2736, 3077)]
SECTIONS = [
    dict(theme='forest', shots=[0, 1], start=0, chapter='Prologue', words=['snap!']),
    dict(theme='ice', shots=[2, 3], start=1, chapter='Chapter V', words=['KRRK']),
    dict(theme='royal', shots=[4, 5], start=0, chapter='Chapter IV', words=['TA-DAA!']),
    dict(theme='forest', shots=[6, 7, 8], start=1, chapter='Chapter III', words=['rustle', 'crk!']),
    dict(theme='galaxy', shots=[9, 10, 11], start=0, chapter='Chapter II', words=['fwoosh', 'VWOOOM']),
    dict(theme='royal', shots=[12, 13], start=1, chapter='Chapter I', words=['hmph!']),
]

# ------------------------------------------------------------------ or take it all from a story (--story <project dir>)
STORY = None; PAGE_SFX = True; CAPTIONS = []
FONTS = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'fonts')
if '--story' in sys.argv:
    import os, json, importlib.util
    i = sys.argv.index('--story'); proj = sys.argv[i + 1]; del sys.argv[i:i + 2]
    spec = importlib.util.spec_from_file_location('story_eat', os.path.join(proj, 'story_eat.py'))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    STORY = importlib.util.module_from_spec(spec); spec.loader.exec_module(STORY)
    ks = [math.ceil(sh.t0 * FPS) for sh in STORY.SHOTS] + [math.ceil(STORY.TOTAL * FPS)]
    SHOT_FRAMES = [(ks[i], ks[i + 1]) for i in range(len(STORY.SHOTS))]
    SECTIONS = STORY.PAGES
    PAGE_SFX = getattr(STORY, 'PAGE_SFX', True)
    if getattr(STORY, 'CAPTIONS_ON_TOP', False):
        fix = {k.lower(): v for k, v in getattr(STORY, 'FIX', {}).items()}
        ws = []
        for ln in json.load(open(os.path.join(proj, 'voice', 'vo_words.json'), encoding='utf-8')):
            for w in ln['words']:
                raw = w['word'].strip(); k = raw.lower()
                if k in fix: raw = fix[k]
                if raw: ws.append((w['start'], w['end'], raw))
        CAPTIONS = [ws[i:i + 3] for i in range(0, len(ws), 3)]

_cap_font = {}
def draw_caption(img, T):
    """3-word karaoke caption, fixed on screen above the moving pages (same look as make5)."""
    from PIL import Image, ImageDraw, ImageFont
    cur = None
    for gi, g in enumerate(CAPTIONS):
        a, b = g[0][0], g[-1][1]
        nxt = CAPTIONS[gi + 1][0][0] if gi + 1 < len(CAPTIONS) else b + 0.4
        if a - 0.05 <= T < max(b + 0.25, min(nxt, b + 0.6)): cur = g
    if not cur: return img
    words = [w[2].upper().strip(',') for w in cur]
    y0, y1 = int(H * 0.64), int(H * 0.76)
    im = Image.fromarray(img[y0:y1, :, ::-1].copy()); d = ImageDraw.Draw(im)
    size = int(W * 0.068)
    while True:
        if size not in _cap_font:
            f = ImageFont.truetype(__import__('os').path.join(FONTS, 'Montserrat[wght].ttf'), size)
            try: f.set_variation_by_axes([800])
            except Exception: pass
            _cap_font[size] = f
        f = _cap_font[size]; sp = d.textlength(' ', font=f); wd = [d.textlength(w, font=f) for w in words]
        if sum(wd) + sp * (len(words) - 1) <= W * 0.9 or size < W * 0.04: break
        size = int(size * 0.92)
    x = (W - (sum(wd) + sp * (len(words) - 1))) / 2; y = H * 0.70 - y0
    for (a, b, _), w, ww in zip(cur, words, wd):
        on = a - 0.03 <= T < b + 0.08
        d.text((x, y - (H * 0.006 if on else 0)), w, font=f, fill=(255, 214, 40) if on else (255, 255, 255),
               stroke_width=max(3, int(W * 0.008)), stroke_fill=(0, 0, 0), anchor='lm')
        x += ww + sp
    img[y0:y1] = np.asarray(im)[:, :, ::-1]
    return img

# ------------------------------------------------------------------ page geometry
def layout(sec):
    n = len(sec['shots'])
    PWW, PHH = 2 * PW + GUT + 2 * MAR, n * PH + (n - 1) * GUT + 2 * MAR
    rects, crossings = [], []
    for i in range(n):
        col = (sec['start'] + i) % 2
        x0 = MAR + col * (PW + GUT); y0 = MAR + i * (PH + GUT)
        rects.append((x0, y0, x0 + PW, y0 + PH))
    for i in range(n - 1):
        ca = (sec['start'] + i) % 2
        gy0 = MAR + i * (PH + GUT) + PH
        crossings.append(dict(cx=MAR + PW + GUT / 2, cy=gy0 + GUT / 2, s=1 if ca == 0 else -1, gy0=gy0, gy1=gy0 + GUT))
    return PWW, PHH, rects, crossings

# ------------------------------------------------------------------ torn shot edges
def torn_poly(rng, lo, hi, step):
    out = []
    for (x0, y0), (x1, y1) in [((0, 0), (PW, 0)), ((PW, 0), (PW, PH)), ((PW, PH), (0, PH)), ((0, PH), (0, 0))]:
        L = math.hypot(x1 - x0, y1 - y0); n = max(2, int(L / step)); nx, ny = (y1 - y0) / L, -(x1 - x0) / L
        for k in range(n):
            t = k / n; j = rng.uniform(lo, hi) * (1 if k % 2 == 0 else 0.45)
            out.append((x0 + (x1 - x0) * t - nx * j, y0 + (y1 - y0) * t - ny * j))
    return np.array(out, np.float32)

def shot_layers(rng):
    inner = torn_poly(rng, 4, 34, 30); outer = torn_poly(rng, -40, -14, 34)
    size = (PH + 2 * M_, PW + 2 * M_)
    def mask(poly):
        m = np.zeros(size, np.uint8); cv2.fillPoly(m, [np.round((poly + M_) * 4).astype(np.int32)], 255, cv2.LINE_AA, shift=2); return m
    ink = np.zeros(size, np.uint8)
    cv2.polylines(ink, [np.round((inner + M_) * 4).astype(np.int32)], True, 255, 11, cv2.LINE_AA, shift=2)
    return dict(inner=mask(inner), ink=ink, shadow=cv2.GaussianBlur(mask(outer), (0, 0), 18))

# ------------------------------------------------------------------ page drawing
def aff(cx, cy, cw):
    s = W / cw
    return np.array([[s, 0, W / 2 - s * cx], [0, s, H / 2 - s * cy], [0, 0, 1]], np.float64)

def blend(dst, src, alpha):
    a = alpha.astype(np.float32)[:, :, None] * (1 / 255)
    dst[:] = (dst.astype(np.float32) * (1 - a) + src.astype(np.float32) * a).astype(np.uint8)

def draw_view(page, cam, frames):
    """frames: {local shot index: BGR frame} for the shots that should be drawn"""
    Mp = aff(*cam)
    out = cv2.warpAffine(page['art']['img'], Mp[:2], (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    s = W / cam[2]
    for i, fr in frames.items():
        x0r, y0r = page['rects'][i][:2]
        A = Mp @ np.array([[1, 0, x0r], [0, 1, y0r], [0, 0, 1]], np.float64)
        Am = A @ np.array([[1, 0, -M_], [0, 1, -M_], [0, 0, 1]], np.float64)
        cs = Am @ np.array([[0, PW + 2 * M_, PW + 2 * M_, 0], [0, 0, PH + 2 * M_, PH + 2 * M_], [1, 1, 1, 1]])
        sh = (28 * s, 36 * s)
        x0 = int(max(0, math.floor(cs[0].min()))); x1 = int(min(W, math.ceil(cs[0].max() + sh[0])))
        y0 = int(max(0, math.floor(cs[1].min()))); y1 = int(min(H, math.ceil(cs[1].max() + sh[1])))
        if x1 <= x0 or y1 <= y0: continue
        bw, bh = x1 - x0, y1 - y0
        off = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float64)
        Ab, Amb = (off @ A)[:2], (off @ Am)[:2]
        L = page['layers'][i]; roi = out[y0:y1, x0:x1]
        Ash = Amb.copy(); Ash[0, 2] += sh[0]; Ash[1, 2] += sh[1]
        shd = cv2.warpAffine(L['shadow'], Ash, (bw, bh))
        roi[:] = (roi.astype(np.float32) * (1 - 0.5 * shd.astype(np.float32)[:, :, None] / 255)).astype(np.uint8)
        pic = cv2.warpAffine(fr, Ab, (bw, bh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        blend(roi, pic, cv2.warpAffine(L['inner'], Amb, (bw, bh)))
        inkc = np.empty_like(roi); inkc[:] = page['art']['ink']
        blend(roi, inkc, cv2.warpAffine(L['ink'], Amb, (bw, bh)))
    return out

def cam_for(page, i):
    x0, y0, x1, y1 = page['rects'][i]
    return ((x0 + x1) / 2, (y0 + y1) / 2, PW * Z)

# ------------------------------------------------------------------ motion
def slide_curve(t):
    if t < 0.22: return -0.04 * math.sin(math.pi / 2 * t / 0.22)
    if t < 0.62:
        u = (t - 0.22) / 0.40; return -0.04 + 1.07 * (1 - (1 - u) ** 3)
    u = (t - 0.62) / 0.38; return 1.03 - 0.03 * (1 - (1 - u) ** 2)

def misprint(img, vx, vy):
    sp = math.hypot(vx, vy)
    if sp < 4: return img
    d = min(7.0, 0.05 * sp) / sp
    b, g, r = cv2.split(img)
    sh = lambda ch, f: cv2.warpAffine(ch, np.float32([[1, 0, -vx * d * f], [0, 1, -vy * d * f]]), (W, H), borderMode=cv2.BORDER_REPLICATE)
    return cv2.merge([sh(b, 1.0), g, sh(r, -0.6)])

_YY, _XX = np.mgrid[0:H, 0:W].astype(np.float32)

def tear_line(seed):
    r = np.random.default_rng(seed)
    ys = np.arange(H, dtype=np.float32)
    base = W * 0.5 + 70 * np.sin(ys / 340 + r.uniform(0, 6)) + 30 * np.sin(ys / 97 + r.uniform(0, 6))
    jag = np.repeat(r.uniform(-26, 26, H // 18 + 1), 18)[:H] * np.where((np.arange(H) // 18) % 2 == 0, 1, .5)
    return (base + cv2.GaussianBlur(jag.reshape(-1, 1).astype(np.float32), (1, 0), 3).ravel()).astype(np.float32)

def tear_up(old, new, t, seed=0, paper=(240, 236, 226)):
    """the page rips from the bottom edge upward, the halves gape open, then both are yanked up and away"""
    X = tear_line(seed)
    amax = math.radians(7)
    if t < 0.45:
        p = t / 0.45; p = p * p * (3 - 2 * p)
        ytip = H * (1 - p)
        ang_of = lambda y: amax * p * np.clip((y - ytip) / (H * 0.7), 0, 1)
        dx = dy = 0.0; extra = 0.0
    else:
        q = (t - 0.45) / 0.55; e = q * q
        ytip = 0.0
        ang_of = lambda y: amax * np.clip((y - ytip) / (H * 0.7), 0, 1)
        extra = math.radians(24) * e; dx = W * 0.75 * e; dy = -H * 0.45 * e
    out = new.astype(np.float32)
    pivx = float(X[int(min(H - 1, max(0, ytip)))]); pivy = ytip
    halves = []
    for side in (-1, 1):                                        # -1 left half, +1 right half
        a = side * -(ang_of(_YY) + extra)                       # left half swings counter-clockwise
        # inverse map: output -> source (undo translation, then rotation about the tip)
        ox = _XX - side * dx - pivx; oy = _YY - dy - pivy
        ca, sa = np.cos(-a), np.sin(-a)
        sx = (ox * ca - oy * sa + pivx).astype(np.float32); sy = (ox * sa + oy * ca + pivy).astype(np.float32)
        img = cv2.remap(old, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT).astype(np.float32)
        syc = np.clip(sy, 0, H - 1).astype(np.int32)
        edge = X[syc]
        inside = (sx >= 0) & (sx < W) & (sy >= 0) & (sy < H)
        mine = inside & ((sx < edge) if side < 0 else (sx >= edge))
        band = mine & (np.abs(sx - edge) < 13) & (sy > ytip)
        fib = (np.sin(sy * 0.9) * 0.5 + 0.5) * 18
        img[band] = np.array(paper, np.float32) - fib[band][:, None]
        halves.append((img, mine))
    # shadows of both halves on the next page
    allm = np.zeros((H, W), np.float32)
    for _, m in halves: allm = np.maximum(allm, m.astype(np.float32))
    sh = cv2.GaussianBlur(allm, (0, 0), 30); sh = np.roll(sh, 26, 0)
    out *= (1 - 0.5 * sh)[:, :, None]
    for img, m in halves: out[m] = img[m]
    return np.clip(out, 0, 255).astype(np.uint8)

def rip_diag(old, new, t, seed=3):
    """the big one before #1: a tug, then the page rips diagonally and the halves fly apart"""
    if t < 0.12:
        dxs = [6, -5, 3, -2][min(3, int(t / 0.12 * 4))]
        return cv2.warpAffine(old, np.float32([[1, 0, dxs], [0, 1, 0]]), (W, H), borderMode=cv2.BORDER_REPLICATE)
    t = (t - 0.12) / 0.88
    r = np.random.default_rng(seed); n = 26
    xs = np.linspace(-80, W + 80, n); ys = np.linspace(H * 0.30, H * 0.70, n) + r.uniform(-60, 60, n) * np.where(np.arange(n) % 2 == 0, 1, 0.4)
    line = np.stack([xs, ys], 1).astype(np.float32)
    top = np.vstack([[[-200, -200], [W + 200, -200]], line[::-1]]).astype(np.float32)
    bot = np.vstack([line, [[W + 200, H + 200], [-200, H + 200]]]).astype(np.float32)
    e = t ** 2.2; out = new.copy()
    for poly, sign in ((top, -1), (bot, 1)):
        m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.round(poly * 4).astype(np.int32)], 255, cv2.LINE_AA, shift=2)
        band = np.zeros((H, W), np.uint8); cv2.polylines(band, [np.round(line * 4).astype(np.int32)], False, 255, 22, cv2.LINE_AA, shift=2)
        band = cv2.bitwise_and(band, m); piece = old.copy(); piece[band > 0] = (245, 245, 240)
        R = cv2.getRotationMatrix2D((W / 2, H / 2 + sign * H * 0.25), sign * 14 * e, 1.0); R[0, 2] += sign * W * 0.18 * e; R[1, 2] += sign * H * 0.75 * e
        pw = cv2.warpAffine(piece, R, (W, H)); mw = cv2.warpAffine(m, R, (W, H))
        sh = cv2.GaussianBlur(mw, (0, 0), 25)
        out = (out.astype(np.float32) * (1 - 0.45 * sh.astype(np.float32)[:, :, None] / 255)).astype(np.uint8)
        blend(out, pw, mw)
    return out

# ------------------------------------------------------------------ shot readers (forward only, frozen past the ends)
class Shot:
    def __init__(self, path, n):
        self.cap = cv2.VideoCapture(path); self.n = n; self.cur = -1; self.frame = None
    def get(self, k):
        k = max(0, min(self.n - 1, k))
        while self.cur < k:
            ok, f = self.cap.read()
            if not ok: self.n = self.cur + 1; break
            if f.shape[1] != PW or f.shape[0] != PH: f = cv2.resize(f, (PW, PH), interpolation=cv2.INTER_LINEAR)
            self.frame = f; self.cur += 1
        return self.frame

# ------------------------------------------------------------------ sound for the transitions
def sfx_track(events, n_frames, SR=48000):
    N = int(SR * n_frames / FPS) + SR; out = np.zeros(N, np.float32); rng = np.random.default_rng(1)
    def bn(n, lo, hi):
        x = rng.standard_normal(n); Xf = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / SR); Xf[(f < lo) | (f > hi)] = 0
        y = np.fft.irfft(Xf, n); return y / np.abs(y).max()
    def add(t, sig, g):
        i = int(t * SR); out[i:i + len(sig)] += sig[:max(0, N - i)] * g
    def whoosh(d):
        n = int(SR * d); t = np.linspace(0, 1, n)
        env = np.where(t < 0.22, 0.15 * t / 0.22, np.sin(np.pi * np.clip((t - 0.22) / 0.5, 0, 1)) ** 1.5)
        return (bn(n, 300, 1800) * (1 - t) + bn(n, 1200, 6000) * t) * env
    def rip(d):
        n = int(SR * d); t = np.linspace(0, 1, n); c = (rng.random(n) < 0.004).astype(np.float32); c = np.convolve(c, np.hanning(240), 'same')
        return (bn(n, 800, 9000) * 0.7 * (0.5 + 0.5 * np.sin(t * 90 * np.pi) ** 2) + c * 0.9) * np.minimum(1, t * 12) * np.exp(-t * 2.6)
    for kind, f0, frames in events:
        t = f0 / FPS
        if kind == 'slide': add(t, whoosh(frames / FPS), 0.55)
        elif kind == 'tear': add(t, rip(frames / FPS + 0.15), 0.75)
        else: add(t, rip(frames / FPS + 0.2), 0.9)
    return out / (np.abs(out).max() + 1e-6) * 0.8

def main():
    shots_dir, mix_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    t0 = time.time()
    # pages
    built = []
    for k, sec in enumerate(SECTIONS):
        PWW, PHH, rects, crossings = layout(sec)
        art = pages.make_page(sec['theme'], PWW, PHH, crossings, seed=10 + k, chapter=sec['chapter'], words=sec.get('words'))
        rng = np.random.default_rng(100 + k)
        built.append(dict(art=art, rects=rects, layers=[shot_layers(rng) for _ in rects]))
        print(f'page {k} ({sec["theme"]}) ready  {time.time() - t0:.0f}s', flush=True)
    where = {}                                       # shot index -> (section, local index)
    for k, sec in enumerate(SECTIONS):
        for j, si in enumerate(sec['shots']): where[si] = (k, j)
    shots = [Shot(f'{shots_dir}/shot_{i:02d}.mp4', b - a) for i, (a, b) in enumerate(SHOT_FRAMES)]
    N = SHOT_FRAMES[-1][1]
    N = min(N, int(__import__('os').environ.get('COMPOSE_N', N)))   # preview: stop early
    # transitions at every cut
    trans = []
    for i in range(1, len(SHOT_FRAMES)):
        c = SHOT_FRAMES[i][0]; (ka, _), (kb, _) = where[i - 1], where[i]
        if ka == kb: trans.append(('slide', c - SLIDE_H, c + SLIDE_H, i - 1, i))
        elif kb == len(SECTIONS) - 1: trans.append(('rip', c - RIP_H, c + RIP_H, i - 1, i))
        else: trans.append(('tear', c - TEAR_H, c + TEAR_H, i - 1, i))
    def shot_frame(si, f): return shots[si].get(f - SHOT_FRAMES[si][0])
    def shot_at(f):
        for i, (a, b) in enumerate(SHOT_FRAMES):
            if a <= f < b: return i
        return len(SHOT_FRAMES) - 1
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', out_path + '.video.mp4'], stdin=subprocess.PIPE)
    ti = 0; prev_cam = None
    for f in range(N):
        while ti < len(trans) and f >= trans[ti][2]: ti += 1
        tr = trans[ti] if ti < len(trans) and trans[ti][1] <= f < trans[ti][2] else None
        if tr is None:
            si = shot_at(f); k, j = where[si]; pg = built[k]
            img = draw_view(pg, cam_for(pg, j), {j: shot_frame(si, f)}); prev_cam = None
        else:
            kind, a, b, sa, sb = tr; t = (f - a + 1) / (b - a)
            fa, fb = shot_frame(sa, f), shot_frame(sb, f)
            (ka, ja), (kb, jb) = where[sa], where[sb]
            if kind == 'slide':
                pg = built[ka]; c0, c1 = cam_for(pg, ja), cam_for(pg, jb); e = slide_curve(t)
                cam = (c0[0] + (c1[0] - c0[0]) * e, c0[1] + (c1[1] - c0[1]) * e, c0[2])
                img = draw_view(pg, cam, {ja: fa, jb: fb})
                if prev_cam is not None:
                    s_ = W / cam[2]; img = misprint(img, (cam[0] - prev_cam[0]) * s_, (cam[1] - prev_cam[1]) * s_)
                prev_cam = cam
            else:
                old = draw_view(built[ka], cam_for(built[ka], ja), {ja: fa})
                new = draw_view(built[kb], cam_for(built[kb], jb), {jb: fb})
                img = tear_up(old, new, t, seed=sa) if kind == 'tear' else rip_diag(old, new, t)
                prev_cam = None
        if CAPTIONS: img = draw_caption(np.ascontiguousarray(img), f / FPS)
        enc.stdin.write(img.tobytes())
        if f % 300 == 0: print(f'frame {f}/{N}  {time.time() - t0:.0f}s', flush=True)
    enc.stdin.close(); enc.wait()
    if not PAGE_SFX:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out_path + '.video.mp4', '-i', mix_path, '-map', '0:v', '-map', '1:a',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', out_path], check=True)
        print('done', out_path, f'{time.time() - t0:.0f}s'); return
    # sound: original mix + quiet transition effects
    sfx = sfx_track([(k, a, b - a) for (k, a, b, _, _) in trans], N)
    w = wave.open(out_path + '.sfx.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
    w.writeframes((sfx * 32767).astype(np.int16).tobytes()); w.close()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out_path + '.video.mp4', '-i', mix_path, '-i', out_path + '.sfx.wav',
                    '-filter_complex', '[2:a]volume=0.32[s];[1:a][s]amix=inputs=2:normalize=0:duration=first[a]',
                    '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', out_path], check=True)
    print('done', out_path, f'{time.time() - t0:.0f}s')

if __name__ == '__main__':
    main()
