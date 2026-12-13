"""Titanik sahnesi (03-titanik) — make_video.py motoru için.

Çekimler ses parçalarına (gorev.json "segmentler") bağlı; her kesmede zemin değişir
(uretim_notlari.md #4: dakikada >= 10 belirgin kesme). 0. karede kanca yazısı tam görünür (#1),
ilk 2 sn içinde olay var (#2), gemi ekranın büyük kısmını kaplar (#3).
Tüm çizimler bu dosyada; referanslardan yalnızca yapı alındı.
"""
import math
import random

try:
    import cairo
except ImportError:  # pragma: no cover
    import cairocffi as cairo

W, H = 1080, 1920
mv = None
BASE = None

NIGHT1, NIGHT2 = (8, 14, 30), (4, 26, 48)
SEA = (8, 48, 86)
HULL = (22, 26, 34)
HULL_RED = (122, 34, 32)
BUFF = (214, 160, 70)
WATER = (76, 195, 255)
BP_DARK1, BP_DARK2 = (12, 44, 98), (6, 26, 64)
BP_LIGHT = (232, 243, 255)
NAVY = (14, 40, 92)
GREEN = (60, 207, 142)
CREAM = (240, 222, 186)

# gemi geometrisi (gemi koordinatı; pruva solda, su hattı y=40, omurga y=122, üst güverte y=-80, perde üstü y=-30)
HULL_PTS = [(-508, -92), (455, -80), (490, -60), (500, -30), (470, 40), (430, 108), (380, 122),
            (-430, 122), (-468, 100), (-490, 40)]
BH = [-440, -385, -320, -255, -190, -125, -60, 5, 70, 135, 200, 265, 330, 390, 435]
EDGES = [-488] + BH + [472]
DECK, BHTOP, KEEL, WL = -80, -30, 122, 40
FUNNELS = [-215, -80, 55, 190]
TEARS = [(-455, 92), (-405, 98), (-350, 101), (-290, 103), (-225, 104)]


# ---------------------------------------------------------------- yardımcılar
def sm(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def cl(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def col(ctx, c, a=1.0):
    ctx.set_source_rgba(c[0] / 255, c[1] / 255, c[2] / 255, a)


def line(ctx, x0, y0, x1, y1, c, w, a=1.0):
    col(ctx, c, a)
    ctx.set_line_width(w)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(x0, y0)
    ctx.line_to(x1, y1)
    ctx.stroke()


def grad_bg(ctx, c1, c2):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *(v / 255 for v in c1))
    g.add_color_stop_rgb(1, *(v / 255 for v in c2))
    ctx.set_source(g)
    ctx.paint()


def grid(ctx, c, a, step=60):
    col(ctx, c, a)
    ctx.set_line_width(1.5)
    for x in range(0, W + 1, step):
        ctx.move_to(x, 0); ctx.line_to(x, H)
    for y in range(0, H + 1, step):
        ctx.move_to(0, y); ctx.line_to(W, y)
    ctx.stroke()


def yazi(ctx, s, cx, y, size, renk, a=1.0, kontur=12, kontur_renk=(4, 7, 14)):
    if a <= 0.01:
        return
    mv.set_font(ctx, size)
    w = mv.text_w(ctx, s)
    ctx.move_to(cx - w / 2, y)
    ctx.text_path(s)
    if kontur:
        col(ctx, kontur_renk, 0.95 * a)
        ctx.set_line_width(kontur)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
    col(ctx, renk, a)
    ctx.fill()


def hap(ctx, x, y, s, a, renk, zemin=(8, 14, 28), size=38, ok=None):
    """Etiket hapı (ok: işaret edilen nokta)."""
    if a <= 0.01:
        return
    mv.set_font(ctx, size)
    w = mv.text_w(ctx, s)
    if ok:
        line(ctx, x, y, ok[0], ok[1], renk, 4, 0.9 * a)
        col(ctx, renk, a)
        ctx.arc(ok[0], ok[1], 8, 0, 2 * math.pi)
        ctx.fill()
    mv.round_rect(ctx, x - w / 2 - 24, y - size * 0.95, w + 48, size * 1.55, size * 0.77)
    col(ctx, zemin, 0.92 * a)
    ctx.fill_preserve()
    col(ctx, renk, 0.95 * a)
    ctx.set_line_width(3.5)
    ctx.stroke()
    col(ctx, renk, a)
    ctx.move_to(x - w / 2, y + size * 0.05)
    ctx.show_text(s)


def pop(t, t0, k=0.25, d=0.18):
    return 1 + k * (1 - sm((t - t0) / d))


def punch(t, t0):
    return 1 + 0.06 * (1 - sm((t - t0) / 0.22))


# ---------------------------------------------------------------- gemi dönüşümü
def anchor_for(P, D, s, ang):
    """Gemi noktası P'nin ekranda D'ye düşmesi için gereken çapa (su hattı merkezi)."""
    px, py = P[0] * s, (P[1] - WL) * s
    c, si = math.cos(ang), math.sin(ang)
    return D[0] - (px * c - py * si), D[1] - (px * si + py * c)


def ship_tf(ctx, cx, cy, s, ang):
    ctx.translate(cx, cy)
    ctx.rotate(ang)
    ctx.scale(s, s)
    ctx.translate(0, -WL)


def hull_path(ctx):
    ctx.move_to(*HULL_PTS[0])
    for p in HULL_PTS[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def ship_art(ctx):
    """Gece silueti: gövde (alt kısım kırmızı), üst yapı, bacalar, lomboz ışıkları."""
    for fx in FUNNELS:
        ctx.move_to(fx - 19, -124)
        ctx.line_to(fx + 19, -124)
        ctx.line_to(fx + 37, -292)
        ctx.line_to(fx - 1, -292)
        ctx.close_path()
        col(ctx, BUFF, 1)
        ctx.fill()
        ctx.move_to(fx + 30, -260); ctx.line_to(fx + 37, -292); ctx.line_to(fx - 1, -292); ctx.line_to(fx + 4, -260)
        ctx.close_path()
        col(ctx, (16, 16, 18), 1)
        ctx.fill()
    for mx, top in ((-430, -330), (370, -320)):
        line(ctx, mx, -90, mx + 8, top, (190, 190, 190), 3, 0.8)
    line(ctx, -422, -326, 378, -316, (190, 190, 190), 1.5, 0.5)
    col(ctx, (232, 228, 214), 1)
    ctx.rectangle(-340, -126, 640, 46)
    ctx.fill()
    ctx.rectangle(-352, -140, 60, 18)
    ctx.fill()
    ctx.save()
    hull_path(ctx)
    ctx.clip()
    col(ctx, HULL, 1)
    ctx.paint()
    col(ctx, HULL_RED, 1)
    ctx.rectangle(-600, 46, 1200, 200)
    ctx.fill()
    col(ctx, (230, 230, 230), 0.9)
    ctx.rectangle(-600, 40, 1200, 6)
    ctx.fill()
    ctx.restore()
    rnd = random.Random(5)
    for y in (-60, -36, -12):
        for x in range(-456, 446, 17):
            if rnd.random() < 0.72:
                col(ctx, (255, 214, 120), 0.85)
                ctx.arc(x, y, 2.6, 0, 2 * math.pi)
                ctx.fill()


def comp_path(ctx, i):
    ctx.rectangle(EDGES[i], BHTOP, EDGES[i + 1] - EDGES[i], KEEL - BHTOP + 4)


def fill_water(ctx, cx, cy, s, ang, fills, renk=WATER, a=0.8):
    """Bölmelere su: su yüzeyi gemi eğilse de ekranda yatay kalır."""
    for i, f in enumerate(fills):
        if f <= 0.001:
            continue
        ctx.save()
        ship_tf(ctx, cx, cy, s, ang)
        hull_path(ctx)
        ctx.clip()
        comp_path(ctx, i)
        ctx.clip()
        l, r = EDGES[i], EDGES[i + 1]
        bot = max(ctx.user_to_device(l, KEEL)[1], ctx.user_to_device(r, KEEL)[1])
        top = min(ctx.user_to_device(l, BHTOP)[1], ctx.user_to_device(r, BHTOP)[1])
        lvl = bot + (top - bot) * cl(f)
        ctx.set_matrix(BASE)
        g = cairo.LinearGradient(0, lvl, 0, bot)
        g.add_color_stop_rgba(0, renk[0] / 255, renk[1] / 255, renk[2] / 255, a)
        g.add_color_stop_rgba(1, renk[0] / 400, renk[1] / 400, renk[2] / 300, a)
        ctx.set_source(g)
        ctx.rectangle(0, lvl, W, H)
        ctx.fill()
        col(ctx, (220, 245, 255), 0.9 * a)
        ctx.rectangle(0, lvl - 2, W, 4)
        ctx.fill()
        ctx.restore()


def ship_plan(ctx, cx, cy, s, ang, renk=(235, 244, 255), n_bh=15, t_bh=None, numbers=0.0,
              hl=None, hl_renk=None, govde=None):
    """Teknik çizim: gövde hattı, güverteler, perdeler (n_bh tane), bölme numaraları."""
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    lw = 3.2 / s
    if govde:
        hull_path(ctx)
        col(ctx, govde[0], govde[1])
        ctx.fill()
    if hl:
        for i in hl:
            comp_path(ctx, i)
            col(ctx, hl_renk or mv.HOT, 0.28)
            ctx.fill_preserve()
            col(ctx, hl_renk or mv.HOT, 0.95)
            ctx.set_line_width(lw * 1.4)
            ctx.stroke()
    hull_path(ctx)
    col(ctx, renk, 0.95)
    ctx.set_line_width(lw * 1.3)
    ctx.stroke()
    col(ctx, renk, 0.55)
    ctx.set_line_width(lw * 0.8)
    ctx.move_to(-500, DECK + 2); ctx.line_to(470, DECK + 2)
    ctx.stroke()
    ctx.set_dash([10 / s, 8 / s])
    ctx.move_to(-488, BHTOP); ctx.line_to(470, BHTOP)
    ctx.stroke()
    ctx.set_dash([])
    for k, x in enumerate(BH[:n_bh]):
        d = 1.0 if t_bh is None else sm(t_bh[k])
        if d <= 0:
            continue
        col(ctx, renk, 0.95)
        ctx.set_line_width(lw * 1.2)
        ctx.move_to(x, BHTOP - (1 - d) * 120)
        ctx.line_to(x, BHTOP - (1 - d) * 120 + (KEEL - BHTOP))
        ctx.stroke()
    ctx.restore()
    if numbers > 0.01:
        ctx.save()
        ship_tf(ctx, cx, cy, s, ang)
        for i in range(16):
            x = (EDGES[i] + EDGES[i + 1]) / 2
            dx, dy = ctx.user_to_device(x, 60)
            ctx.save()
            ctx.set_matrix(BASE)
            a = cl(numbers * 16 - i)
            yazi(ctx, str(i + 1), dx, dy + 10, int(26 * min(1.6, s)), renk, a, 0)
            ctx.restore()
        ctx.restore()


def sea(ctx, y, a_over=None):
    """Deniz: a_over verilirse ön plana yarı saydam katman (gövdenin su altı kısmı soluk görünür)."""
    if a_over is None:
        g = cairo.LinearGradient(0, y, 0, H)
        g.add_color_stop_rgb(0, SEA[0] / 255, SEA[1] / 255, SEA[2] / 255)
        g.add_color_stop_rgb(1, 2 / 255, 12 / 255, 24 / 255)
        ctx.set_source(g)
        ctx.rectangle(0, y, W, H - y)
        ctx.fill()
    else:
        col(ctx, (6, 36, 66), a_over)
        ctx.rectangle(0, y, W, H - y)
        ctx.fill()
        line(ctx, 0, y, W, y, (150, 200, 235), 3, 0.7)


def night(ctx, t):
    grad_bg(ctx, NIGHT1, NIGHT2)
    rnd = random.Random(11)
    for _ in range(90):
        x, y = rnd.uniform(0, W), rnd.uniform(0, 1100)
        tw = 0.5 + 0.5 * math.sin(t * 3 + x)
        col(ctx, (220, 230, 255), 0.25 + 0.4 * tw * rnd.random())
        ctx.arc(x, y, rnd.uniform(0.8, 2.2), 0, 2 * math.pi)
        ctx.fill()
    mv.glow(ctx, 880, 260, 220, (200, 215, 255), 0.18)


def stream(ctx, x0, y0, x1, y1, t, a):
    """Perdenin üstünden taşan su."""
    if a <= 0.01:
        return
    col(ctx, WATER, 0.9 * a)
    ctx.set_line_width(14)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(x0, y0)
    ctx.curve_to(x0 + 30, y0 - 18, x0 + 40, y0 + 10, x0 + 34, y1)
    ctx.stroke_preserve()
    ctx.set_dash([18, 14], -t * 260)
    col(ctx, (225, 248, 255), 0.9 * a)
    ctx.set_line_width(5)
    ctx.stroke()
    ctx.set_dash([])


# ---------------------------------------------------------------- çekimler
def cekim_zamanlari(tl):
    seg = mv.TASK.get("segmentler") or []
    s = tl.starts
    g = lambda i, d: seg[i][0] + d if len(seg) > i else None  # noqa: E731
    return [("A", 0.0), ("B", 1.25), ("C", g(1, -0.05) or s[0] + 0.8 * tl.durs[0]), ("D", s[1]),
            ("E", g(3, -0.1) or s[1] + 0.55 * tl.durs[1]), ("F", s[2]), ("G", s[3]), ("H", s[4]), ("I", s[5]),
            ("J", g(8, -0.1) or s[5] + 0.5 * tl.durs[5]), ("K", s[6]), ("K2", s[6] + 0.5 * tl.durs[6]),
            ("L", s[7]), ("M", g(11, -0.1) or s[7] + 0.65 * tl.durs[7])]


def hangi_cekim(t, tl):
    cz = cekim_zamanlari(tl)
    ad, t0 = cz[0]
    for a, b in cz:
        if t >= b:
            ad, t0 = a, b
    return ad, t0


def kanca_yazisi(ctx, a=1.0):
    satir = mv.HOOK_WORDS or [("TİTANİK'İ", "WHITE"), ("DEV BİR YARIK", "HOT"), ("MI BATIRDI?", "YELLOW")]
    for (s, c), y, size in zip(satir, (335, 462, 566), (72, 118, 86)):
        yazi(ctx, s, 540, y, size, mv.color(c), a, 16)


def gash(ctx, p, a):
    if p <= 0 or a <= 0.01:
        return
    rnd = random.Random(2)
    pts = [(-470 + k * 22, 70 + rnd.uniform(-7, 7)) for k in range(21)]
    n = max(2, int(len(pts) * p))
    for w, c, al in ((26, mv.HOT, 0.25), (10, mv.HOT, 1.0), (3, (255, 230, 200), 0.9)):
        col(ctx, c, al * a)
        ctx.set_line_width(w)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(*pts[0])
        for q in pts[1:n]:
            ctx.line_to(*q)
        ctx.stroke()


def shot_hook(ctx, t, ad, t0):
    night(ctx, t)
    if ad == "A":
        s, cx, cy, ang = 1.12, 560, 930, 0.0
    else:
        s = 2.3 * punch(t, t0) if ad == "B" else 2.3
        cx, cy = anchor_for((-260, 62), (540, 1010), s, 0)
        ang = 0.0
    sx = sy = 0
    if ad == "C":
        k = 1 - sm((t - t0) / 0.45)
        sx, sy = 16 * k * math.sin(t * 90), 12 * k * math.cos(t * 70)
    cx, cy = cx + sx, cy + sy
    sea_y = cy
    sea(ctx, sea_y)
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    ship_art(ctx)
    ctx.restore()
    sea(ctx, sea_y, 0.55)
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    gp = sm((t - 0.25) / 0.85)
    ga = 1.0 if ad != "C" else 1 - sm((t - t0 - 0.15) / 0.3)
    gash(ctx, gp, ga * (0.85 + 0.15 * math.sin(t * 12)))
    ctx.restore()
    if ad in ("A", "B"):
        kanca_yazisi(ctx)
        if ad == "B":
            col(ctx, (255, 80, 60), 0.5 * (1 - sm((t - t0) / 0.14)))
            ctx.paint()
    else:
        col(ctx, (255, 40, 30), 0.22 * (1 - sm((t - t0) / 0.5)) + 0.08)
        ctx.paint()
        k = pop(t, t0, 0.5, 0.16)
        ctx.save()
        ctx.translate(540, 1010)
        ctx.scale(k, k)
        for d in (-1, 1):
            line(ctx, -230, -230 * d, 230, 230 * d, (20, 4, 4), 62, 0.9)
            line(ctx, -230, -230 * d, 230, 230 * d, mv.HOT, 44, 1)
        ctx.restore()
        k2 = pop(t, t0, 0.35, 0.16)
        ctx.save()
        ctx.translate(540, 470)
        ctx.scale(k2, k2)
        yazi(ctx, "DEĞİL.", 0, 60, 190, mv.HOT, 1, 22)
        ctx.restore()
        col(ctx, (255, 255, 255), 0.5 * (1 - sm((t - t0) / 0.12)))
        ctx.paint()


def shot_underwater(ctx, t, t0, t1):
    grad_bg(ctx, (6, 58, 72), (2, 18, 26))
    for k in range(6):  # ışık huzmeleri
        x = (k * 230 + t * 40) % 1400 - 200
        ctx.move_to(x, 0); ctx.line_to(x + 120, 0); ctx.line_to(x - 180, 1300); ctx.line_to(x - 260, 1300)
        ctx.close_path()
        col(ctx, (160, 230, 240), 0.05)
        ctx.fill()
    pz = punch(t, t0)
    ctx.save()
    ctx.translate(540, 760); ctx.scale(pz, pz); ctx.translate(-540, -760)
    # gövde levhaları
    top, bot = 360, 840
    col(ctx, (40, 48, 60), 1)
    ctx.rectangle(-20, top, W + 40, bot - top)
    ctx.fill()
    col(ctx, (100, 36, 34), 1)
    ctx.rectangle(-20, top + 120, W + 40, bot - top - 120)
    ctx.fill()
    for r, y in enumerate(range(top, bot, 96)):
        off = 95 if r % 2 else 0
        for x in range(-200 + off, W + 200, 190):
            col(ctx, (14, 16, 20), 0.6)
            ctx.set_line_width(3)
            ctx.rectangle(x, y, 190, 96)
            ctx.stroke()
            for rx in range(x + 12, x + 190, 22):
                col(ctx, (200, 200, 200), 0.18)
                ctx.arc(rx, y + 8, 2.4, 0, 2 * math.pi)
                ctx.fill()
    g = cairo.LinearGradient(0, bot - 40, 0, bot)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.5)
    ctx.set_source(g)
    ctx.rectangle(0, bot - 40, W, 40)
    ctx.fill()
    # buzdağı (sağdan sola kayar)
    u = sm((t - t0) / max(t1 - t0 - 0.3, 0.5))
    ox = 1380 - 1150 * u
    tip = ox - 250
    berg = [(-250, -10), (-150, -70), (-40, -40), (60, -110), (190, -60), (300, -90), (420, 40),
            (360, 260), (100, 340), (-160, 280), (-280, 120)]
    ctx.save()
    ctx.translate(ox, 925)
    ctx.scale(0.75, 0.75)
    ctx.move_to(*berg[0])
    for p in berg[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    g = cairo.LinearGradient(0, -110, 0, 340)
    g.add_color_stop_rgb(0, 0.86, 0.95, 1)
    g.add_color_stop_rgb(1, 0.35, 0.62, 0.78)
    ctx.set_source(g)
    ctx.fill()
    for a_, b_ in ((0, 6), (3, 8), (1, 9)):
        line(ctx, *berg[a_], *berg[b_], (255, 255, 255), 2, 0.25)
    ctx.restore()
    # ince yırtıklar
    xs = [930, 760, 590, 420, 250]
    for k, x in enumerate(xs):
        if tip > x:
            continue
        a = sm((x - tip) / 60)
        ctx.save()
        ctx.translate(x, 790 + (k % 2) * 18)
        ctx.rotate(-0.12)
        col(ctx, (4, 6, 8), a)
        ctx.move_to(-46, 0)
        for j in range(1, 9):
            ctx.line_to(-46 + j * 11.5, (j % 2) * 7 - 3)
        for j in range(8, -1, -1):
            ctx.line_to(-46 + j * 11.5, (j % 2) * 7 + 3)
        ctx.close_path()
        ctx.fill()
        mv.glow(ctx, 0, 0, 70, mv.HOT, 0.35 * a)
        ctx.restore()
        for b in range(5):  # kabarcıklar
            ph = (t * 1.3 + b * 0.21 + k * 0.13) % 1
            col(ctx, (210, 245, 255), 0.6 * a * (1 - ph))
            ctx.arc(x + math.sin(b * 2 + t * 4) * 10, 790 - ph * 120, 3 + b % 3, 0, 2 * math.pi)
            ctx.fill()
    ctx.restore()
    hap(ctx, 540, 1265, "İNCE YIRTIKLAR", sm((t - t0 - 1.2) / 0.3), mv.HOT, ok=(420, 800))


def shot_square(ctx, t, t0):
    grad_bg(ctx, BP_LIGHT, (214, 232, 252))
    grid(ctx, (180, 205, 236), 0.8)
    pz = punch(t, t0)
    ctx.save()
    ctx.translate(540, 800); ctx.scale(pz, pz); ctx.translate(-540, -800)
    floor = 1070
    line(ctx, 80, floor, 1000, floor, NAVY, 4, 0.7)
    sq = (250, floor - 300, 300, 300)
    m = sm((t - t0 - 0.15) / 0.7)
    starts = [(160, 560), (330, 520), (540, 580), (760, 520), (930, 560)]
    for k, (x, y) in enumerate(starts):
        tx, ty = sq[0] + 60 + (k % 3) * 90, sq[1] + 70 + (k // 3) * 120
        px, py = x + (tx - x) * m, y + (ty - y) * m
        a = 1 - sm((t - t0 - 0.75) / 0.2)
        ctx.save()
        ctx.translate(px, py)
        ctx.rotate(-0.15)
        col(ctx, mv.HOT, a)
        ctx.rectangle(-40, -5, 80, 10)
        ctx.fill()
        ctx.restore()
    f = sm((t - t0 - 0.7) / 0.35)
    col(ctx, mv.HOT, 0.85 * f)
    ctx.rectangle(*sq)
    ctx.fill()
    col(ctx, NAVY, 1)
    ctx.set_line_width(5)
    ctx.set_dash([14, 10])
    ctx.rectangle(*sq)
    ctx.stroke()
    ctx.set_dash([])
    da = sm((t - t0 - 0.9) / 0.3)
    line(ctx, sq[0], floor + 40, sq[0] + 300, floor + 40, NAVY, 3, da)
    yazi(ctx, "1 m", sq[0] + 150, floor + 95, 46, NAVY, da, 0)
    line(ctx, sq[0] - 40, sq[1], sq[0] - 40, floor, NAVY, 3, da)
    ctx.save()
    ctx.translate(sq[0] - 62, sq[1] + 150)
    ctx.rotate(-math.pi / 2)
    yazi(ctx, "1 m", 0, 0, 46, NAVY, da, 0)
    ctx.restore()
    # ölçek için insan silueti (çizim, ölçü iddiası yok)
    hx = 790
    col(ctx, NAVY, 0.9)
    ctx.arc(hx, floor - 495, 44, 0, 2 * math.pi)
    ctx.fill()
    mv.round_rect(ctx, hx - 62, floor - 440, 124, 230, 40)
    ctx.fill()
    ctx.rectangle(hx - 50, floor - 240, 40, 240)
    ctx.rectangle(hx + 10, floor - 240, 40, 240)
    ctx.fill()
    k = pop(t, t0 + 0.95, 0.3, 0.18)
    ctx.save()
    ctx.translate(sq[0] + 150, sq[1] - 70)
    ctx.scale(k, k)
    yazi(ctx, "≈ 1 m²", 0, 0, 120, NAVY, sm((t - t0 - 0.9) / 0.2), 14, (255, 255, 255))
    ctx.restore()
    ctx.restore()
    hap(ctx, 540, 1200, "TOPLAM AÇIKLIK", sm((t - t0 - 1.1) / 0.3), (255, 255, 255), NAVY)


def bp_bg(ctx, c1=BP_DARK1, c2=BP_DARK2, gc=(60, 110, 190), ga=0.28):
    grad_bg(ctx, c1, c2)
    grid(ctx, gc, ga)


def plan_shot(ctx, t, t0, ad):
    """F, G, H: teknik çizim kesit."""
    if ad == "F":
        bp_bg(ctx)
    elif ad == "G":
        bp_bg(ctx, (6, 58, 54), (3, 30, 30), (60, 160, 140), 0.25)
    else:
        bp_bg(ctx, (64, 10, 16), (24, 4, 6), (170, 60, 60), 0.22)
        mv.glow(ctx, 540, 820, 700, (255, 40, 40), 0.12 + 0.08 * math.sin(t * 8))
    pz = punch(t, t0)
    fills = [0.0] * 16
    ang, sink = 0.0, 0.0
    if ad == "G":
        for k in range(4):
            fills[k] = sm((t - t0 - 0.25 - 0.22 * k) / 0.8)
        ang, sink = -math.radians(2.5) * sm((t - t0 - 0.2) / 1.6), 12 * sm((t - t0 - 0.2) / 1.6)
    elif ad == "H":
        fills[:4] = [1, 1, 1, 1]
        fills[4] = sm((t - t0 - 0.35) / 1.0)
        ang = -math.radians(2.5 + 2.5 * sm((t - t0 - 0.3) / 1.6))
        sink = 12 + 18 * sm((t - t0 - 0.3) / 1.6)
    sea_y = 830
    if ad == "F":
        s = 0.98 * pz
        cx, cy = 540, sea_y + sink
    else:  # kesmede kamera açısı da değişsin (G: pruvaya yakın, H: 5. bölmeye)
        s = (1.75 if ad == "G" else 1.35) * pz
        cx, cy = anchor_for(((-300 if ad == "G" else -150), WL), (560, sea_y), s, ang)
        cy += sink
    col(ctx, WATER, 0.12)
    ctx.rectangle(0, sea_y, W, 420)
    ctx.fill()
    ctx.set_dash([16, 12])
    line(ctx, 0, sea_y, W, sea_y, WATER, 3, 0.8)
    ctx.set_dash([])
    fill_water(ctx, cx, cy, s, ang, fills)
    if ad == "F":
        tb = [(t - t0 - 0.15 - 0.11 * k) / 0.25 for k in range(15)]
        num = sm((t - t0 - 1.85) / 0.8)
        ship_plan(ctx, cx, cy, s, ang, t_bh=tb, numbers=num)
        hap(ctx, 540, 1150, "16 SU GEÇİRMEZ BÖLME", sm((t - t0 - 0.4) / 0.3), (255, 255, 255), BP_DARK2)
    else:
        ship_plan(ctx, cx, cy, s, ang, numbers=1.0,
                  hl=([0, 1, 2, 3] if ad == "G" else [4]), hl_renk=(GREEN if ad == "G" else mv.HOT))
    if ad == "G":
        a = sm((t - t0 - 1.2) / 0.3)
        k = pop(t, t0 + 1.2, 0.3)
        ctx.save()
        ctx.translate(540, 1080); ctx.scale(k, k)
        col(ctx, GREEN, a)
        ctx.arc(0, 0, 58, 0, 2 * math.pi)
        ctx.fill()
        col(ctx, (255, 255, 255), a)
        ctx.set_line_width(13)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(-26, 2); ctx.line_to(-6, 22); ctx.line_to(28, -20)
        ctx.stroke()
        ctx.restore()
        hap(ctx, 540, 1220, "4 BÖLME DOLSA → YÜZER", a, GREEN, (4, 30, 28))
    elif ad == "H":
        a = sm((t - t0 - 0.2) / 0.25)
        n5 = sm((t - t0 - 1.0) / 0.2)
        mv.set_font(ctx, 140)
        yazi(ctx, "4", 400, 1150, 140, (255, 255, 255), a, 14)
        yazi(ctx, "→", 540, 1140, 110, mv.PALE, a, 12)
        ctx.save()
        ctx.translate(680, 1100); k = pop(t, t0 + 1.0, 0.5); ctx.scale(k, k)
        yazi(ctx, "5", 0, 50, 160, mv.HOT, n5, 16)
        ctx.restore()
        hap(ctx, 540, 1290, "EN AZ 5 BÖLME DOLDU", n5, mv.HOT, (40, 6, 8))


def shot_closeup(ctx, t, t0):
    bp_bg(ctx)
    ang = -math.radians(5)
    s = 3.4 * punch(t, t0)
    P = (BH[4], -50)
    cx, cy = anchor_for(P, (600, 760), s, ang)
    fills = [1, 1, 1, 1, 0.9 + 0.1 * sm((t - t0) / 2.5)] + [0] * 11
    fill_water(ctx, cx, cy, s, ang, fills)
    ship_plan(ctx, cx, cy, s, ang, numbers=0)
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    top_dev = ctx.user_to_device(BH[4], BHTOP)
    deck_dev = ctx.user_to_device(BH[4], DECK + 2)
    deck_l = ctx.user_to_device(BH[4] - 70, DECK + 2)
    ctx.restore()
    # perde vurgusu
    line(ctx, top_dev[0], top_dev[1], top_dev[0], top_dev[1] + 520, (255, 255, 255), 9, 1)
    a = sm((t - t0 - 0.3) / 0.3)
    ctx.set_dash([12, 10])
    col(ctx, mv.YELLOW, a)
    ctx.set_line_width(5)
    ctx.move_to(top_dev[0] + 40, top_dev[1]); ctx.line_to(deck_dev[0] + 40, deck_dev[1])
    ctx.stroke()
    ctx.set_dash([])
    for p in (top_dev, deck_dev):
        line(ctx, p[0] + 22, p[1], p[0] + 58, p[1], mv.YELLOW, 5, a)
    mv.glow(ctx, top_dev[0], top_dev[1], 90, mv.YELLOW, 0.4 * a)
    hap(ctx, 760, top_dev[1] + 130, "PERDE BURADA BİTİYOR", a, mv.YELLOW, ok=(top_dev[0] + 6, top_dev[1] + 4), size=34)
    hap(ctx, 330, deck_l[1] - 70, "EN ÜST GÜVERTE", sm((t - t0 - 0.8) / 0.3), (255, 255, 255),
        ok=deck_l, size=34)
    hap(ctx, 540, 1200, "DUVAR TAVANA ULAŞMIYOR", sm((t - t0 - 1.3) / 0.3), mv.YELLOW, (30, 24, 6))


def ice_tray(ctx, x, y, a, t):
    if a <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(-0.12)
    mv.round_rect(ctx, -110, -40, 220, 80, 14)
    col(ctx, (230, 240, 255), 0.95 * a)
    ctx.fill()
    for k in range(4):
        col(ctx, WATER, 0.9 * a)
        lvl = cl(1.4 - k * 0.35 + (t % 2) * 0.1)
        ctx.rectangle(-100 + k * 51, 30 - 58 * min(1, lvl), 44, 58 * min(1, lvl))
        ctx.fill()
        col(ctx, (120, 140, 170), a)
        ctx.rectangle(-100 + k * 51, -28, 44, 58)
        ctx.set_line_width(3)
        ctx.stroke()
    ctx.restore()
    hap(ctx, x, y + 92, "BUZ KALIBI GİBİ", a, (255, 255, 255), size=28)


def shot_spill(ctx, t, t0, t1):
    night(ctx, t)
    u = sm((t - t0) / max(t1 - t0, 0.5))
    ang = -math.radians(5 + 7 * u)
    sink = 30 + 50 * u
    s = 1.55 * punch(t, t0)
    sea_y = 900
    cx, cy = anchor_for((-60, 40 + sink / 1.55), (560, sea_y), s, ang)
    sea(ctx, sea_y)
    fills = [1, 1, 1, 1, 1] + [0.0] * 11
    starts = [t0 + 0.25, t0 + 1.05, t0 + 1.85]
    for k, ts in enumerate(starts):
        fills[5 + k] = sm((t - ts) / 0.8)
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    hull_path(ctx)
    col(ctx, (18, 24, 36), 0.92)
    ctx.fill()
    ctx.restore()
    fill_water(ctx, cx, cy, s, ang, fills)
    ship_plan(ctx, cx, cy, s, ang, numbers=1.0)
    sea(ctx, sea_y, 0.45)
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    pts = [(ctx.user_to_device(BH[4 + k], BHTOP), ctx.user_to_device(BH[4 + k] + 30, KEEL)) for k in range(3)]
    ctx.restore()
    for k, ((x0, y0), (x1, y1)) in enumerate(pts):
        a = sm((t - starts[k] + 0.1) / 0.15) * (1 - sm((t - starts[k] - 0.85) / 0.2))
        stream(ctx, x0, y0, x1, y1, t, a)
    ice_tray(ctx, 840, 1130, sm((t - t0 - 0.5) / 0.3), t)


def shot_final(ctx, t, t0, ad):
    night(ctx, t)
    ang = -math.radians(16)
    sea_y = 900
    if ad == "K":
        s = 0.86 * punch(t, t0)
        cx, cy = 560, sea_y + 150 + 25 * sm((t - t0) / 1.6)
    else:
        s = 1.9 * punch(t, t0)
        cx, cy = anchor_for((-330, 60), (560, 820), s, ang)
    sea(ctx, sea_y)
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    ship_art(ctx)
    ctx.restore()
    sea(ctx, sea_y, 0.5)
    if ad == "K2":
        ship_plan(ctx, cx, cy, s, ang, renk=(255, 230, 200), numbers=0, hl=[0, 1, 2, 3, 4])
    ctx.save()
    ship_tf(ctx, cx, cy, s, ang)
    tears = [ctx.user_to_device(*p) for p in TEARS]
    left = ctx.user_to_device(EDGES[0], 135)
    right = ctx.user_to_device(EDGES[5], 135)
    ctx.restore()
    for k, (x, y) in enumerate(tears):
        mv.glow(ctx, x, y, 40 * s, mv.HOT, 0.6 + 0.3 * math.sin(t * 9 + k))
        col(ctx, (255, 220, 180), 1)
        ctx.arc(x, y, 4 * s, 0, 2 * math.pi)
        ctx.fill()
    if ad == "K":
        hap(ctx, 540, 1170, "DELİK KÜÇÜK", sm((t - t0 - 0.3) / 0.3), (255, 255, 255))
    else:
        a = sm((t - t0 - 0.2) / 0.3)
        line(ctx, left[0], left[1], right[0], right[1], mv.YELLOW, 8, a)
        for p in (left, right):
            line(ctx, p[0], p[1] - 22, p[0], p[1] + 22, mv.YELLOW, 8, a)
        hap(ctx, 540, 1200, "AMA 5 BÖLMEYE YAYILMIŞ", a, mv.YELLOW, (30, 24, 6))


def sepia_deck(ctx, t, t0, karart=0.0):
    grad_bg(ctx, (92, 66, 40), (34, 22, 12))
    koyu = (30, 20, 12)
    mv.glow(ctx, 540, 560, 600, CREAM, 0.12)
    # güverte
    ctx.move_to(0, 1010); ctx.line_to(W, 980); ctx.line_to(W, H); ctx.line_to(0, H)
    ctx.close_path()
    col(ctx, (58, 40, 24), 1)
    ctx.fill()
    for k in range(14):
        line(ctx, k * 90 - 300, H, 540 + (k - 7) * 30, 1000, (40, 28, 16), 3, 0.7)
    line(ctx, 0, 940, W, 912, koyu, 7)
    for x in range(0, W + 1, 40):
        line(ctx, x, 940 - x * 0.026, x, 1010 - x * 0.028, koyu, 4)
    # vinçler (davit) ve filikalar
    pz = punch(t, t0)
    for k in range(8):
        x = 90 + k * 128
        y0 = 1000 - x * 0.028
        ctx.save()
        ctx.translate(x, y0)
        ctx.scale(pz, pz)
        col(ctx, koyu, 1)
        ctx.set_line_width(12)
        ctx.move_to(0, 0); ctx.line_to(0, -250); ctx.curve_to(0, -300, 40, -310, 60, -280)
        ctx.stroke()
        if k in (0, 2, 3, 6):
            line(ctx, 60, -280, 60, -190, koyu, 3)
            ctx.move_to(-20, -200); ctx.line_to(140, -200); ctx.curve_to(128, -140, -4, -140, -14, -200)
            ctx.close_path()
            col(ctx, (210, 196, 170), 1)
            ctx.fill()
        else:
            sway = 6 * math.sin(t * 2 + k)
            line(ctx, 60, -280, 60 + sway, -140, koyu, 3, 0.8)
        ctx.restore()
    rnd = random.Random(8)
    for k in range(24):
        hx, hy = 30 + k * 44 + rnd.uniform(-10, 10), 1130 + rnd.uniform(-25, 25)
        col(ctx, (20, 13, 8), 1)
        ctx.arc(hx, hy, 24, 0, 2 * math.pi)
        ctx.fill()
        ctx.rectangle(hx - 32, hy + 18, 64, 300)
        ctx.fill()
        if rnd.random() < 0.4:
            ctx.rectangle(hx - 15, hy - 60, 30, 42)
            ctx.rectangle(hx - 26, hy - 22, 52, 8)
            ctx.fill()
    if karart > 0:
        col(ctx, (6, 4, 2), 0.72 * karart)
        ctx.paint()


def shot_question(ctx, t, t0):
    sepia_deck(ctx, t, t0)
    a = sm((t - t0) / 0.2)
    yazi(ctx, "HERKESE YETECEK", 540, 380, 84, CREAM, a, 16, (20, 12, 6))
    yazi(ctx, "FİLİKA YOKTU.", 540, 480, 84, CREAM, a, 16, (20, 12, 6))
    k = pop(t, t0 + 0.9, 0.35)
    ctx.save()
    ctx.translate(540, 590); ctx.scale(k, k)
    yazi(ctx, "NEDEN?", 0, 30, 120, mv.YELLOW, sm((t - t0 - 0.9) / 0.15), 18, (20, 12, 6))
    ctx.restore()


def shot_cta(ctx, t, t0):
    sepia_deck(ctx, t, t0, sm((t - t0) / 0.25))
    ta = sm((t - t0) / 0.25)
    k = pop(t, t0, 0.12, 0.25)
    ctx.save()
    ctx.translate(540, 720); ctx.scale(k, k); ctx.translate(-540, -720)
    mv.round_rect(ctx, 120, 520, 840, 410, 48)
    col(ctx, (12, 20, 38), 0.95 * ta)
    ctx.fill_preserve()
    col(ctx, mv.BLUE, 0.85 * ta)
    ctx.set_line_width(5)
    ctx.stroke()
    mv.draw_text_center(ctx, mv.CTA["label"], 540, 640, 44, mv.PALE, ta)
    mv.draw_text_center(ctx, mv.CTA["line1"], 540, 770, 96, mv.WHITE, ta)
    mv.draw_text_center(ctx, mv.CTA["line2"], 540, 875, 78, mv.BLUE, ta)
    ctx.restore()


# ---------------------------------------------------------------- başlık + altyazı
def ust_bilgi(ctx, t, tl):
    mv.set_font(ctx, 28)
    w = max(330, mv.text_w(ctx, mv.BRAND) + 56)
    mv.round_rect(ctx, 60, 110, w, 64, 32)
    col(ctx, (6, 10, 22), 0.78)
    ctx.fill()
    col(ctx, mv.PALE, 1)
    ctx.move_to(88, 152)
    ctx.show_text(mv.BRAND)
    i = tl.idx(t)
    head = mv.STAGES[i]["head"]
    if head:
        ta = sm((t - tl.starts[i]) / 0.25)
        yazi(ctx, head, 540, 272 + (1 - ta) * 16, 62, mv.HEAD_COLORS.get(head, mv.WHITE), ta, 12)


def parcalar(metin):
    kel, out, cur = metin.split(), [], []
    for w in kel:
        if cur and (len(cur) >= 2 or len(" ".join(cur + [w])) > 13 or cur[-1][-1] in ".?!,;:"):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def altyazi(ctx, t, ad):
    if ad in ("A", "B", "C", "L", "M"):
        return
    seg = mv.TASK.get("segmentler") or []
    aktif = None
    for k, (a, b, s) in enumerate(seg):
        nxt = seg[k + 1][0] if k + 1 < len(seg) else b + 0.5
        if a <= t < min(nxt, b + 0.5):
            aktif = (a, b, s)
    if not aktif:
        return
    a, b, s = aktif
    pc = parcalar(s)
    tot = sum(len(" ".join(p)) for p in pc)
    acc, j, tb = 0, 0, a
    for k, p in enumerate(pc):
        st = a + (b - a) * acc / tot
        if t >= st:
            j, tb = k, st
        acc += len(" ".join(p)) + 1
    p = pc[j]
    size = 92
    mv.set_font(ctx, size)
    while mv.text_w(ctx, " ".join(p)) > 960 and size > 60:
        size -= 4
        mv.set_font(ctx, size)
    y = 1430
    k = pop(t, tb, 0.12, 0.12)
    ctx.save()
    ctx.translate(540, y - size * 0.35); ctx.scale(k, k); ctx.translate(-540, -(y - size * 0.35))
    x = 540 - mv.text_w(ctx, " ".join(p)) / 2
    for wi, w in enumerate(p):
        mv.set_font(ctx, size)
        ctx.move_to(x, y)
        ctx.text_path(w)
        col(ctx, (4, 7, 14), 0.95)
        ctx.set_line_width(15)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
        col(ctx, mv.YELLOW if wi == len(p) - 1 else mv.WHITE, 1)
        ctx.fill()
        x += mv.text_w(ctx, w + " ")
    ctx.restore()


# ---------------------------------------------------------------- kare
def draw_frame(ctx, t, tl, modul):
    global mv, BASE
    mv = modul
    BASE = ctx.get_matrix()
    ad, t0 = hangi_cekim(t, tl)
    cz = dict(cekim_zamanlari(tl))
    sira = [a for a, _ in cekim_zamanlari(tl)]
    t1 = cz[sira[sira.index(ad) + 1]] if sira.index(ad) + 1 < len(sira) else tl.total
    if ad in ("A", "B", "C"):
        shot_hook(ctx, t, ad, t0)
    elif ad == "D":
        shot_underwater(ctx, t, t0, t1)
    elif ad == "E":
        shot_square(ctx, t, t0)
    elif ad in ("F", "G", "H"):
        plan_shot(ctx, t, t0, ad)
    elif ad == "I":
        shot_closeup(ctx, t, t0)
    elif ad == "J":
        shot_spill(ctx, t, t0, t1)
    elif ad in ("K", "K2"):
        shot_final(ctx, t, t0, ad)
    elif ad == "L":
        shot_question(ctx, t, t0)
    else:
        shot_cta(ctx, t, t0)
    ctx.set_matrix(BASE)
    ust_bilgi(ctx, t, tl)
    altyazi(ctx, t, ad)


# ---------------------------------------------------------------- ses efektleri (ses_kurgu.py okur)
def efektler(tl):
    """(zaman, tür, kazanç dB[, süre]) — kesmeler ve vurgu anları. Türler ses_kurgu.py'de sentezlenir."""
    cz = dict(cekim_zamanlari(tl))
    out = [(0.25, "yirtik", -10), (cz["B"], "whoosh", -14), (cz["C"], "vurus", -6), (cz["D"], "whoosh", -12),
           (cz["E"], "whoosh", -14), (cz["E"] + 0.95, "pop", -12), (cz["F"], "whoosh", -14),
           (cz["G"], "whoosh", -16), (cz["G"] + 1.2, "ding", -12), (cz["H"], "whoosh", -14),
           (cz["H"] + 1.0, "alarm", -16), (cz["I"], "whoosh", -14), (cz["J"], "whoosh", -14),
           (cz["J"] + 0.2, "su", -18, 2.6), (cz["K"], "whoosh", -12), (cz["K2"], "whoosh", -16),
           (cz["L"], "whoosh", -14), (cz["M"], "whoosh", -12), (cz["M"] + 0.1, "ding", -14)]
    return out
