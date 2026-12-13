#!/usr/bin/env python3
"""Nasil Oluyor Bu? — Short video motoru (pilot: 'Buzdolabi soguk uretmez').

Kullanim:
  python3 make_video.py out.mp4 [--task gorev.json] [--durations durations.json]
                                [--audio ses.wav] [--auto-durations] [--stills t1,t2,...]

--task           : JSON gorev dosyasi (cumleler, asamalar, kanca, CTA, marka). Verilmezse
                   pilot buzdolabi icerigi kullanilir (orijinal davranis).
--durations      : 8 sayilik liste (cumle basina saniye). Varsayilan: tahmin.
--auto-durations : --audio'daki sessizliklerden cumle surelerini cikarir (ses-goruntu senkronu).
--stills         : video yerine verilen saniyelerde PNG kare uretir.

Bagimliliklar: pycairo (veya cairocffi), ffmpeg (PATH'te ya da FFMPEG ortam degiskeninde).
"""
try:
    import cairo  # pycairo (Windows'ta tek komutla kurulur)
except ImportError:  # pragma: no cover
    import cairocffi as cairo
import math, json, subprocess, sys, os, argparse, re, shutil, glob
from multiprocessing import Pool

W, H, FPS = 1080, 1920, 30

# ---------------------------------------------------------------- content (pilot defaults)
SENTENCES = [
    "Buzdolabı aslında soğuk üretmiyor.",
    "O sadece ısıyı içeriden alıp dışarı taşıyor.",
    "İçindeki soğutucu sıvı buharlaşırken ısıyı emer.",
    "Kompresör gazı sıkıştırır ve sıcaklığını artırır.",
    "Arkadaki borularda ısı odaya verilir ve gaz yeniden sıvıya döner.",
    "Kılcal boru basıncı düşürür, sıvı yine soğur ve döngü tekrar başlar.",
    "Yani buzdolabı bir ısı pompasıdır. Arkası sıcaksa nedeni budur.",
    "Klima da aynı mantıkla çalışır. Sıradaki videoda onu anlatacağım.",
]
MIN_DUR = [2.8, 3.4, 3.6, 3.4, 4.2, 4.6, 4.2, 4.0]
# which loop components are "active" per sentence, and stage headline
STAGES = [
    dict(active=set(),                       head=None),
    dict(active={"evap", "cond"},            head="ISI TAŞINIR"),
    dict(active={"evap"},                    head="1 · BUHARLAŞMA"),
    dict(active={"comp"},                    head="2 · SIKIŞTIRMA"),
    dict(active={"cond"},                    head="3 · YOĞUŞMA"),
    dict(active={"valve"},                   head="4 · BASINÇ DÜŞER"),
    dict(active={"evap", "comp", "cond", "valve"}, head="ISI POMPASI"),
    dict(active=set(),                       head=None),
]
HEAD_COLORS = {"ISI TAŞINIR": (255, 209, 102)}
BRAND = "NASIL ÇALIŞIR?"
HOOK_WORDS = [("BUZDOLABI", "WHITE"), ("SOĞUK", "BLUE"), ("ÜRETMEZ", "HOT")]
CTA = dict(label="SIRADAKİ VİDEO", line1="KLİMA NASIL", line2="SOĞUTUR?")
SCENE = "buzdolabi"
FONT = "Poppins"


def pick_font(name):
    """Poppins yoksa Segoe UI'ye dus (Turkce karakterli, Windows'ta hazir)."""
    dirs = [r"C:\Windows\Fonts", os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts"),
            "/usr/share/fonts", os.path.expanduser("~/.fonts"), "/Library/Fonts"]
    for d in dirs:
        if glob.glob(os.path.join(d, "**", name.replace(" ", "") + "*"), recursive=True):
            return name
    return "Segoe UI" if os.name == "nt" else "DejaVu Sans"


TASK = {}


def apply_task(cfg):
    """Gorev JSON'unu motora uygula. Her surec (Pool cocuklari dahil) bunu cagirir."""
    global SENTENCES, MIN_DUR, STAGES, HEAD_COLORS, BRAND, HOOK_WORDS, CTA, SCENE, FONT, TASK
    TASK = cfg or {}  # sahneler ek alanlari (ör. segmentler) buradan okur
    if cfg:
        SENTENCES = cfg.get("sentences", SENTENCES)
        MIN_DUR = cfg.get("min_dur", MIN_DUR)
        if "stages" in cfg:
            STAGES = [dict(active=set(s.get("active", [])), head=s.get("head")) for s in cfg["stages"]]
        if "head_colors" in cfg:
            HEAD_COLORS = {k: tuple(v) for k, v in cfg["head_colors"].items()}
        BRAND = cfg.get("brand", BRAND)
        if "hook_words" in cfg:
            HOOK_WORDS = [tuple(x) for x in cfg["hook_words"]]
        CTA = cfg.get("cta", CTA)
        SCENE = cfg.get("scene", SCENE)
        FONT = cfg.get("font", FONT)
    assert len(SENTENCES) == len(MIN_DUR) == len(STAGES), "cumle/sure/asama sayilari esit olmali"
    FONT = pick_font(FONT)


def est_durations():
    out = []
    for s, m in zip(SENTENCES, MIN_DUR):
        words = len(s.split())
        out.append(max(m, words / 2.5 + 0.5))
    return out


# ---------------------------------------------------------------- ffmpeg
def ffmpeg_bin(name="ffmpeg"):
    env = os.environ.get("FFMPEG")
    if env and name == "ffmpeg":
        return env
    found = shutil.which(name)
    if found:
        return found
    hits = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages",
                                  "Gyan.FFmpeg*", "*", "bin", name + ".exe"))
    if hits:
        return hits[0]
    sys.exit(f"{name} bulunamadi: PATH'e ekleyin ya da FFMPEG ortam degiskenini ayarlayin.")


def audio_durations(audio, n, noise="-30dB", min_sil=0.25):
    """Ses kaydindaki sessizliklerden n cumlelik sureler cikar.
    En uzun n-1 sessizligin ortasi cumle siniri sayilir."""
    out = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", audio, "-af",
                          f"silencedetect=noise={noise}:d={min_sil}", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    total = float(re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()[2]) + \
        60 * float(re.search(r"Duration: (\d+):(\d+)", out).group(2)) + \
        3600 * float(re.search(r"Duration: (\d+)", out).group(1))
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    gaps = [(e - s, (s + e) / 2) for s, e in zip(starts, ends) if s > 0.05 and e < total - 0.05]
    if len(gaps) < n - 1:
        sys.exit(f"Seste {n - 1} sessizlik bulunamadi ({len(gaps)} bulundu). "
                 "Cumleler arasinda kisa duraklama birakin ya da --durations verin.")
    cuts = sorted(m for _, m in sorted(gaps, reverse=True)[:n - 1])
    bounds = [0.0] + cuts + [total]
    return [round(b - a, 3) for a, b in zip(bounds[:-1], bounds[1:])]


# ---------------------------------------------------------------- palette
BG1 = (10, 17, 32)
BG2 = (18, 32, 58)
WHITE = (245, 247, 250)
BLUE = (76, 195, 255)
PALE = (200, 235, 255)
HOT = (255, 107, 61)
AMBER = (255, 179, 71)
YELLOW = (255, 209, 102)
GRAY = (38, 52, 77)
NAMED = dict(WHITE=WHITE, BLUE=BLUE, PALE=PALE, HOT=HOT, AMBER=AMBER, YELLOW=YELLOW)


def lerp(a, b, t):
    return a + (b - a) * t


def lerpc(c1, c2, t):
    return tuple(lerp(c1[i], c2[i], t) for i in range(3))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def rgba(ctx, c, a=1.0):
    ctx.set_source_rgba(c[0] / 255, c[1] / 255, c[2] / 255, a)


def color(c):
    return NAMED[c] if isinstance(c, str) else tuple(c)


# ---------------------------------------------------------------- geometry
VALVE = (540, 470)
COMP = (540, 960)
EVAP_X, COND_X = 290, 790
Y_TOP, Y_BOT = 470, 960
COIL_Y0, COIL_Y1 = 560, 870
AMP = 34
TEETH = 7


def build_path():
    pts = [VALVE, (EVAP_X, Y_TOP), (EVAP_X, COIL_Y0)]
    # evaporator zigzag going down
    n = TEETH * 2
    for i in range(n + 1):
        y = lerp(COIL_Y0, COIL_Y1, i / n)
        x = EVAP_X + (AMP if i % 2 else -AMP) if 0 < i < n else EVAP_X
        pts.append((x, y))
    pts += [(EVAP_X, Y_BOT), COMP, (COND_X, Y_BOT), (COND_X, COIL_Y1)]
    # condenser zigzag going up
    for i in range(n + 1):
        y = lerp(COIL_Y1, COIL_Y0, i / n)
        x = COND_X + (AMP if i % 2 else -AMP) if 0 < i < n else COND_X
        pts.append((x, y))
    pts += [(COND_X, Y_TOP), VALVE]
    cum = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    def at(pt, start=0):
        best, bi = 1e9, start
        for i in range(start, len(pts)):
            d = math.hypot(pts[i][0] - pt[0], pts[i][1] - pt[1])
            if d < best:
                best, bi = d, i
        return bi
    i_ev0 = at((EVAP_X, COIL_Y0))
    i_ev1 = at((EVAP_X, COIL_Y1), i_ev0)
    i_cp = at(COMP, i_ev1)
    i_cd0 = at((COND_X, COIL_Y1), i_cp)
    i_cd1 = at((COND_X, COIL_Y0), i_cd0 + 1)
    marks = dict(ev0=cum[i_ev0], ev1=cum[i_ev1], comp=cum[i_cp],
                 cd0=cum[i_cd0], cd1=cum[i_cd1], total=cum[-1])
    return pts, cum, marks


PATH, CUM, MARK = build_path()


def point_at(s):
    s %= MARK["total"]
    lo, hi = 0, len(CUM) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if CUM[mid] <= s:
            lo = mid
        else:
            hi = mid
    seg = CUM[hi] - CUM[lo]
    f = (s - CUM[lo]) / seg if seg else 0
    a, b = PATH[lo], PATH[hi]
    return lerp(a[0], b[0], f), lerp(a[1], b[1], f)


def particle_style(s):
    m = MARK
    if s < m["ev0"]:
        return BLUE, 9
    if s < m["ev1"]:
        f = (s - m["ev0"]) / (m["ev1"] - m["ev0"])
        return lerpc(BLUE, PALE, f), lerp(9, 15, f)
    if s < m["comp"]:
        return PALE, 15
    if s < m["cd0"]:
        f = (s - m["comp"]) / (m["cd0"] - m["comp"])
        return lerpc(PALE, HOT, min(1, f * 2.5)), 16
    if s < m["cd1"]:
        f = (s - m["cd0"]) / (m["cd1"] - m["cd0"])
        return lerpc(HOT, AMBER, f), lerp(16, 9, f)
    return AMBER, 9


# ---------------------------------------------------------------- timeline
class Timeline:
    def __init__(self, durs):
        self.durs = durs
        self.starts = [0.0]
        for d in durs:
            self.starts.append(self.starts[-1] + d)
        self.total = self.starts[-1] + 0.4  # tail

    def idx(self, t):
        for i in range(len(self.durs)):
            if t < self.starts[i + 1]:
                return i
        return len(self.durs) - 1


def comp_hl(tl, comp, t, base=0.35, ramp=0.3):
    """Highlight amount 0..1 for a component (smooth in/out around its stages)."""
    v = 0.0
    for i, st in enumerate(STAGES):
        if comp in st["active"]:
            a, b = tl.starts[i], tl.starts[i + 1]
            up = smooth((t - a) / ramp)
            down = 1 - smooth((t - b) / ramp)
            v = max(v, min(up, down))
    return base + (1 - base) * v


# ---------------------------------------------------------------- drawing helpers
def set_font(ctx, size, bold=True):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def text_w(ctx, s):
    return ctx.text_extents(s)[4]


def draw_text_center(ctx, s, cx, y, size, color, alpha=1.0, bold=True):
    set_font(ctx, size, bold)
    w = text_w(ctx, s)
    rgba(ctx, color, alpha)
    ctx.move_to(cx - w / 2, y)
    ctx.show_text(s)


def round_rect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def glow(ctx, x, y, r, color, a):
    if a <= 0.01:
        return
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, color[0] / 255, color[1] / 255, color[2] / 255, a)
    g.add_color_stop_rgba(1, color[0] / 255, color[1] / 255, color[2] / 255, 0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()


def make_bg():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, BG1[0] / 255, BG1[1] / 255, BG1[2] / 255)
    g.add_color_stop_rgb(1, BG2[0] / 255, BG2[1] / 255, BG2[2] / 255)
    c.set_source(g)
    c.paint()
    # soft glows
    glow(c, 200, 700, 520, BLUE, 0.07)
    glow(c, 900, 760, 520, HOT, 0.06)
    return surf


# ---------------------------------------------------------------- scene pieces
def draw_fridge_icon(ctx, cx, cy, scale, a):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(scale, scale)
    w, h = 300, 470
    round_rect(ctx, -w / 2, -h / 2, w, h, 36)
    rgba(ctx, (27, 42, 68), a)
    ctx.fill_preserve()
    rgba(ctx, BLUE, a)
    ctx.set_line_width(8)
    ctx.stroke()
    # door split
    ctx.move_to(-w / 2 + 8, -h / 2 + 170)
    ctx.line_to(w / 2 - 8, -h / 2 + 170)
    ctx.set_line_width(6)
    rgba(ctx, BLUE, a * 0.8)
    ctx.stroke()
    # handles
    for y0, y1 in ((-h / 2 + 60, -h / 2 + 130), (-h / 2 + 215, -h / 2 + 330)):
        round_rect(ctx, w / 2 - 52, y0, 14, y1 - y0, 7)
        rgba(ctx, PALE, a)
        ctx.fill()
    # snowflake
    sx, sy = -10, -h / 2 + 250
    rgba(ctx, PALE, a)
    ctx.set_line_width(9)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(3):
        ang = k * math.pi / 3
        dx, dy = math.cos(ang) * 62, math.sin(ang) * 62
        ctx.move_to(sx - dx, sy - dy)
        ctx.line_to(sx + dx, sy + dy)
        ctx.stroke()
    ctx.restore()


def draw_hook(ctx, t, tl, a):
    """Hook visual (sentence 0). a = overall alpha."""
    if a <= 0.01:
        return
    pop = smooth(t / 0.45)
    draw_fridge_icon(ctx, 540, 560, 0.85 + 0.04 * (1 - pop), a)
    # red strike ring
    slash = smooth((t - 0.55) / 0.35)
    if slash > 0:
        ctx.save()
        rgba(ctx, (255, 82, 82), a * slash)
        ctx.set_line_width(26)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(540, 560, 255, 0, 2 * math.pi * slash)
        ctx.stroke()
        ctx.move_to(540 - 180 * slash, 560 + 180 * slash)
        ctx.line_to(540 + 180 * slash, 560 - 180 * slash)
        ctx.stroke()
        ctx.restore()
    # headline text
    for i, (s, col) in enumerate(HOOK_WORDS):
        ta = smooth((t - 0.15 - i * 0.18) / 0.3)
        yoff = (1 - ta) * 30
        draw_text_center(ctx, s, 540, 990 + i * 128 + yoff, 120, color(col), a * ta)


def draw_coil(ctx, x, y0, y1, color, alpha, width, amp=AMP):
    n = TEETH * 2
    ctx.move_to(x, y0)
    for i in range(1, n):
        y = lerp(y0, y1, i / n)
        ctx.line_to(x + (amp if i % 2 else -amp), y)
    ctx.line_to(x, y1)
    ctx.set_line_width(width)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    rgba(ctx, color, alpha)
    ctx.stroke()


def draw_arrow(ctx, x, y, dx, size, color, alpha):
    """Arrow pointing along +dx or -dx."""
    if alpha <= 0.01:
        return
    d = 1 if dx >= 0 else -1
    rgba(ctx, color, alpha)
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(x - d * size, y)
    ctx.line_to(x + d * size, y)
    ctx.stroke()
    ctx.move_to(x + d * size, y)
    ctx.line_to(x + d * size * 0.35, y - size * 0.55)
    ctx.line_to(x + d * size * 0.35, y + size * 0.55)
    ctx.close_path()
    ctx.fill()


def draw_diagram(ctx, t, tl, a):
    if a <= 0.01:
        return
    ctx.save()
    # boxes
    bx_y, bx_h = 360, 720
    for (x, col) in ((70, BLUE), (590, HOT)):
        round_rect(ctx, x, bx_y, 420, bx_h, 40)
        rgba(ctx, col, 0.07 * a)
        ctx.fill_preserve()
        rgba(ctx, col, 0.35 * a)
        ctx.set_line_width(4)
        ctx.stroke()
    # wall
    ctx.rectangle(505, bx_y, 70, bx_h)
    rgba(ctx, (60, 78, 108), 0.9 * a)
    ctx.fill()
    draw_text_center(ctx, "BUZDOLABI İÇİ", 280, 1052, 30, PALE, 0.8 * a)
    draw_text_center(ctx, "ODA", 800, 1052, 30, (255, 214, 190), 0.8 * a)

    # pipe base
    ctx.move_to(*PATH[0])
    for p in PATH[1:]:
        ctx.line_to(*p)
    ctx.set_line_width(14)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    rgba(ctx, GRAY, a)
    ctx.stroke()

    he = comp_hl(tl, "evap", t)
    hc = comp_hl(tl, "cond", t)
    hk = comp_hl(tl, "comp", t)
    hv = comp_hl(tl, "valve", t)

    # coils (glow + line)
    for x, col, h in ((EVAP_X, BLUE, he), (COND_X, HOT, hc)):
        if h > 0.4:
            draw_coil(ctx, x, COIL_Y0, COIL_Y1, col, (h - 0.35) * 0.45 * a, 34)
        draw_coil(ctx, x, COIL_Y0, COIL_Y1, col, (0.45 + 0.55 * h) * a, 12)

    # valve (bow tie)
    vx, vy = VALVE
    ctx.save()
    glow(ctx, vx, vy, 90, YELLOW, (hv - 0.35) * 0.6 * a)
    ctx.move_to(vx - 38, vy - 28); ctx.line_to(vx, vy); ctx.line_to(vx - 38, vy + 28); ctx.close_path()
    ctx.move_to(vx + 38, vy - 28); ctx.line_to(vx, vy); ctx.line_to(vx + 38, vy + 28); ctx.close_path()
    rgba(ctx, YELLOW, (0.45 + 0.55 * hv) * a)
    ctx.fill()
    ctx.restore()

    # compressor
    cx, cy = COMP
    glow(ctx, cx, cy, 150, HOT, (hk - 0.35) * 0.7 * a)
    ctx.arc(cx, cy, 62, 0, 2 * math.pi)
    rgba(ctx, (27, 42, 68), a)
    ctx.fill_preserve()
    rgba(ctx, HOT, (0.5 + 0.5 * hk) * a)
    ctx.set_line_width(9)
    ctx.stroke()
    # rotating arrow inside compressor
    ang = t * (4.5 if hk > 0.6 else 1.5)
    ctx.new_sub_path()
    ctx.set_line_width(8)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    rgba(ctx, WHITE, (0.5 + 0.5 * hk) * a)
    ctx.arc(cx, cy, 30, ang, ang + 4.2)
    ctx.stroke()

    # labels
    lab = lambda s, x, y, h, col: draw_text_center(ctx, s, x, y, 27, col, (0.5 + 0.5 * h) * a)
    lab("BUHARLAŞTIRICI", EVAP_X, 1005, he, PALE)
    lab("YOĞUŞTURUCU", COND_X, 1005, hc, (255, 214, 190))
    round_rect(ctx, COMP[0] - 100, COMP[1] - 100, 200, 40, 20)
    rgba(ctx, (12, 20, 38), 0.92 * a)
    ctx.fill()
    lab("KOMPRESÖR", COMP[0], COMP[1] - 72, hk, WHITE)
    lab("KILCAL BORU", VALVE[0], VALVE[1] - 52, hv, YELLOW)

    # heat arrows
    pa = (t * 1.1) % 1.0
    ev_amt = 0.15 + 0.85 * max(smooth(he * 1.6 - 0.6), 0)
    cd_amt = 0.15 + 0.85 * max(smooth(hc * 1.6 - 0.6), 0)
    sync_stage = tl.idx(t) == 1
    if sync_stage:
        ev_amt = cd_amt = 1.0
    for k, y in enumerate((580, 680, 780, 880)):
        ph = (pa + k * 0.23) % 1.0
        # inward arrows into evaporator (food/air heat -> coil)
        xe = lerp(105, 215, ph)
        draw_arrow(ctx, xe, y, +1, 22, AMBER, a * ev_amt * math.sin(math.pi * ph))
        # outward arrows from condenser into room
        xc = lerp(865, 985, ph)
        draw_arrow(ctx, xc, y, +1, 22, HOT, a * cd_amt * math.sin(math.pi * ph))

    # particles
    N = 28
    speed = 330.0
    tot = MARK["total"]
    for k in range(N):
        s = (k * tot / N + t * speed) % tot
        x, y = point_at(s)
        col, r = particle_style(s)
        glow(ctx, x, y, r * 2.6, col, 0.35 * a)
        ctx.arc(x, y, r, 0, 2 * math.pi)
        rgba(ctx, col, a)
        ctx.fill()
    ctx.restore()


def draw_heat_arc(ctx, t, tl, a):
    """Sentence 1: big arrow arc 'ISI' from inside to outside."""
    if a <= 0.01:
        return
    ctx.save()
    prog = smooth((t - tl.starts[1]) / 0.9)
    rgba(ctx, YELLOW, a * 0.95)
    ctx.set_line_width(14)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    x0, y0, x1, y1 = 290, 410, 790, 410
    steps = 40
    n = max(2, int(steps * prog))
    ctx.move_to(x0, y0)
    for i in range(n + 1):
        f = i / steps
        x = lerp(x0, x1, f)
        y = y0 - 70 * math.sin(math.pi * f)
        ctx.line_to(x, y)
    ctx.stroke()
    if prog > 0.95:
        ex, ey = x1, y1
        ctx.move_to(ex + 8, ey + 4)
        ctx.line_to(ex - 28, ey - 30)
        ctx.line_to(ex - 30, ey + 12)
        ctx.close_path()
        ctx.fill()
    ctx.restore()


def draw_header(ctx, t, tl, a):
    # series tag (width follows the brand text)
    set_font(ctx, 28)
    tag_w = max(330, text_w(ctx, BRAND) + 56)
    round_rect(ctx, 60, 110, tag_w, 64, 32)
    rgba(ctx, BLUE, 0.16 * a)
    ctx.fill()
    set_font(ctx, 28)
    rgba(ctx, PALE, a)
    ctx.move_to(88, 152)
    ctx.show_text(BRAND)
    # stage headline
    i = tl.idx(t)
    head = STAGES[i]["head"]
    if head:
        ta = smooth((t - tl.starts[i]) / 0.3)
        col = HEAD_COLORS.get(head, WHITE)
        draw_text_center(ctx, head, 540, 270 + (1 - ta) * 18, 66, col, a * ta)


def wrap_lines(ctx, words, maxw):
    lines, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        if cur and text_w(ctx, trial) > maxw:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def draw_caption(ctx, t, tl):
    i = tl.idx(t)
    a0, b0 = tl.starts[i], tl.starts[i + 1]
    local = clamp((t - a0) / (b0 - a0 - 0.15))
    words = SENTENCES[i].split()
    set_font(ctx, 58)
    lines = wrap_lines(ctx, words, 900)
    # char-proportional word timing
    total_chars = sum(len(w) + 1 for w in words)
    bounds, acc = [], 0
    for w in words:
        bounds.append(acc / total_chars)
        acc += len(w) + 1
    line_h = 84
    box_h = len(lines) * line_h + 44
    top = 1200
    fade_in = smooth((t - a0) / 0.18)
    fade_out = 1 - smooth((t - (b0 - 0.1)) / 0.12) if i < len(SENTENCES) - 1 else 1
    al = min(fade_in, max(fade_out, 0.0)) if i < len(SENTENCES) - 1 else fade_in
    round_rect(ctx, 70, top, 940, box_h, 36)
    rgba(ctx, (6, 10, 20), 0.62 * al)
    ctx.fill()
    set_font(ctx, 58)
    wi = 0
    y = top + 22 + 60
    for ln in lines:
        wtot = text_w(ctx, " ".join(ln))
        x = 540 - wtot / 2
        for w in ln:
            active = local >= bounds[wi]
            rgba(ctx, YELLOW if (active and (wi + 1 >= len(words) or local < bounds[wi + 1])) else WHITE,
                 al * (1.0 if active else 0.72))
            ctx.move_to(x, y)
            ctx.show_text(w)
            x += text_w(ctx, w + " ")
            wi += 1
        y += line_h


def draw_cta(ctx, t, tl, a):
    if a <= 0.01:
        return
    i = len(SENTENCES) - 1
    ta = smooth((t - tl.starts[i] - 0.2) / 0.4)
    round_rect(ctx, 150, 520, 780, 400, 48)
    rgba(ctx, (12, 20, 38), 0.92 * ta * a)
    ctx.fill_preserve()
    rgba(ctx, BLUE, 0.8 * ta * a)
    ctx.set_line_width(5)
    ctx.stroke()
    draw_text_center(ctx, CTA["label"], 540, 650, 44, PALE, ta * a)
    draw_text_center(ctx, CTA["line1"], 540, 760, 84, WHITE, ta * a)
    draw_text_center(ctx, CTA["line2"], 540, 860, 84, BLUE, ta * a)


# ---------------------------------------------------------------- frame
_bg = None


class _Motor:
    """Sahnelere motorun o anki global durumunu verir. (Windows'ta Pool çocuklarında sys.modules[__name__]
    görev uygulanmamış başka bir kopyayı gösterebiliyor; globals() her zaman çalışan kopyadır.)"""
    def __getattr__(self, ad):
        try:
            return globals()[ad]
        except KeyError:
            raise AttributeError(ad) from None


def sahne_modulu(ad):
    """buzdolabi dışındaki sahneler motor/sahne_<ad>.py dosyasında."""
    import importlib
    d = os.path.dirname(os.path.abspath(__file__))
    if d not in sys.path:
        sys.path.insert(0, d)
    return importlib.import_module("sahne_" + ad)


def draw_frame(ctx, surf, t, tl):
    global _bg
    if SCENE != "buzdolabi":
        return sahne_modulu(SCENE).draw_frame(ctx, t, tl, _Motor())
    if _bg is None:
        _bg = make_bg()
    ctx.set_source_surface(_bg, 0, 0)
    ctx.paint()
    i = tl.idx(t)
    hook_end = tl.starts[1]
    # hook fades out as diagram fades in
    hook_a = 1 - smooth((t - (hook_end - 0.1)) / 0.4)
    diag_a = smooth((t - (hook_end - 0.05)) / 0.5)
    last = len(SENTENCES) - 1
    # during CTA the diagram dims behind the card
    if i == last:
        dim = smooth((t - tl.starts[last]) / 0.4)
        diag_a *= 1 - 0.75 * dim
    draw_hook(ctx, t, tl, hook_a)
    draw_diagram(ctx, t, tl, diag_a)
    if i == 1:
        draw_heat_arc(ctx, t, tl, 1.0)
    draw_header(ctx, t, tl, 1.0)
    if i == last:
        draw_cta(ctx, t, tl, 1.0)
    if i > 0:
        draw_caption(ctx, t, tl)


# ---------------------------------------------------------------- render
def frame_bytes(t, tl):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    draw_frame(ctx, surf, t, tl)
    surf.flush()
    return surf, bytes(surf.get_data())


def render_range(args):
    a, b, path, durs, cfg = args
    apply_task(cfg)  # Windows'ta Pool cocuklari global durumu miras almaz
    tl = Timeline(durs)
    tmp = path + ".part.mp4"
    cmd = [ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-g", str(FPS * 2), "-movflags", "+faststart", tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    for f in range(a, b):
        draw_frame(ctx, surf, f / FPS, tl)
        surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    rc = p.wait()
    if rc == 0:
        os.replace(tmp, path)
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--task", help="JSON gorev dosyasi")
    ap.add_argument("--durations")
    ap.add_argument("--audio")
    ap.add_argument("--auto-durations", action="store_true",
                    help="cumle surelerini --audio'daki sessizliklerden cikar")
    ap.add_argument("--stills", help="comma-separated times (s) to dump as PNG instead of rendering")
    a = ap.parse_args()
    cfg = json.load(open(a.task, encoding="utf-8")) if a.task else None
    if cfg and cfg.get("scene", "buzdolabi") != "buzdolabi":
        try:
            sahne_modulu(cfg["scene"])
        except ImportError:
            sys.exit(f"Sahne '{cfg['scene']}' motorda yok (motor/sahne_{cfg['scene']}.py bulunamadi).")
    apply_task(cfg)
    if a.durations:
        durs = json.load(open(a.durations, encoding="utf-8"))
    elif a.auto_durations:
        if not a.audio:
            sys.exit("--auto-durations icin --audio gerekli")
        durs = audio_durations(a.audio, len(SENTENCES))
    else:
        durs = est_durations()
    tl = Timeline(durs)
    print("font", FONT, "| durations", [round(d, 2) for d in durs], "total", round(tl.total, 2))
    if a.stills:
        for ts in a.stills.split(","):
            t = float(ts)
            surf, _ = frame_bytes(t, tl)
            surf.write_to_png(f"{os.path.splitext(a.out)[0]}_still_{t:05.2f}.png")
        return
    nf = int(math.ceil(tl.total * FPS))
    half = nf // 2
    base = os.path.splitext(a.out)[0]
    parts = [(0, half, base + "_p1.mp4", durs, cfg), (half, nf, base + "_p2.mp4", durs, cfg)]
    with Pool(2) as pool:
        rcs = pool.map(render_range, parts)
    if any(rcs):
        sys.exit("render failed")
    lst = base + "_parts.txt"
    with open(lst, "w", encoding="utf-8") as fh:
        for _, _, p, _, _ in parts:
            fh.write(f"file '{os.path.abspath(p)}'\n")
    silent = base + "_silent.mp4"
    subprocess.check_call([ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                           "-c", "copy", silent])
    if a.audio:
        tmp = a.out + ".tmp.mp4"
        subprocess.check_call([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", silent, "-i", a.audio,
                               "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                               "-af", "apad", "-shortest", tmp])  # ses kisaysa sessizlikle uzat, video kesilmesin
        os.replace(tmp, a.out)
        os.remove(silent)
    else:
        os.replace(silent, a.out)
    for _, _, p, _, _ in parts:
        os.remove(p)
    os.remove(lst)
    print("done", a.out)


if __name__ == "__main__":
    main()
