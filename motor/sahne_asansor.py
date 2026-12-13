"""Asansör sahnesi (02-asansor) — make_video.py motoru için.

8 çekim (cümle başına bir kamera açısı), dünya koordinatlarında çizilen bir asansör kuyusu:
makine dairesi (tahrik kasnağı + hız regülatörü), raylar, kabin, halatlar, regülatör ipi,
fren takozları. Kabinin hareketi zamana bağlı bir hız profilinden hesaplanır:
normal iniş → aşırı hız → regülatör kilitlenir → takozlar raya kenetlenir → duruş.

Tüm çizimler bu dosyada; referans videolardan yalnızca yapı (plan sıklığı, kelime altyazı) alındı.
"""
import math
import random

try:
    import cairo
except ImportError:  # pragma: no cover
    import cairocffi as cairo

W, H = 1080, 1920
VC = 790                       # diyagramın ekrandaki dikey merkezi
RAIL_L, RAIL_R, RAIL_W = 300, 780, 16
CAR_X0, CAR_W, CAR_H = 340, 400, 460
Y0 = 1250                      # kabin tavanının başlangıç y'si (dünya)
SHAFT_X0, SHAFT_X1 = 200, 940
ROOM_FLOOR = 330
SHAFT_BOTTOM = 4200
GOV_X, GOV_Y, GOV_R = 860, 200, 45
SHV_X, SHV_Y, SHV_R = 540, 190, 95
ROPES4 = [510, 530, 550, 570]
GROPE_X = GOV_X - GOV_R        # regülatör ipinin kabin tarafı (815)
CLAMP_Y = 290                  # regülatör ipini kilitleyen çene

STEEL = (122, 142, 172)
RAILC = (150, 172, 205)
SHAFT_BG = (8, 13, 26)
SEPIA1, SEPIA2 = (58, 40, 24), (22, 15, 10)

mv = None                      # make_video modülü (draw_frame'de atanır)


# ---------------------------------------------------------------- küçük yardımcılar
def sm(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def cl(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def col(ctx, c, a=1.0):
    ctx.set_source_rgba(c[0] / 255, c[1] / 255, c[2] / 255, a)


def line(ctx, x0, y0, x1, y1, c, w, a=1.0, cap=cairo.LINE_CAP_ROUND):
    col(ctx, c, a)
    ctx.set_line_width(w)
    ctx.set_line_cap(cap)
    ctx.move_to(x0, y0)
    ctx.line_to(x1, y1)
    ctx.stroke()


def local(t, tl, i):
    a, b = tl.starts[i], tl.starts[i + 1]
    return (t - a) / max(b - a, 1e-6), t - a, b - a


# ---------------------------------------------------------------- fizik (kabin konumu)
_fz = {}


def fizik(tl):
    key = tuple(round(s, 4) for s in tl.starts)
    if key in _fz:
        return _fz[key]
    s, d = tl.starts, tl.durs
    a1, a4 = s[1], s[4]
    lock = a4 + 0.62 * d[4]
    eng = s[5] + 0.30 * d[5]
    stop = eng + 0.45 * d[5]
    V0, VMAX = 30.0, 300.0
    ve = VMAX + 40 * (eng - lock)

    def v(t):
        if t < a1:
            return 0.0
        if t < a4:
            return V0
        if t < lock:
            return V0 + (VMAX - V0) * ((t - a4) / (lock - a4)) ** 2
        if t < eng:
            return VMAX + 40 * (t - lock)
        if t < stop:
            return ve * (1 - sm((t - eng) / (stop - eng)))
        return 0.0

    dt = 0.01
    n = int((tl.total + 2) / dt) + 2
    ys, vs = [float(Y0)], [0.0]
    for k in range(1, n):
        vv = v(k * dt)
        vs.append(vv)
        ys.append(ys[-1] + vv * dt)
    f = dict(ys=ys, vs=vs, dt=dt, lock=lock, eng=eng, stop=stop, vmax=ve, V0=V0)
    f["ylock"] = ys[min(int(lock / dt), n - 1)]
    _fz[key] = f
    return f


def car_y(f, t):
    return f["ys"][cl(int(t / f["dt"]), 0, len(f["ys"]) - 1)]


def hiz(f, t):
    return f["vs"][cl(int(t / f["dt"]), 0, len(f["vs"]) - 1)]


# ---------------------------------------------------------------- kamera
def kamera(i, t, tl, f):
    y = car_y(f, t)
    cams = {
        0: (540, Y0 + 90, 0.9),
        1: (540, y + 200, 0.78),
        2: (540, y + 170, 0.86),
        3: (700, 230, 1.3),
        4: (800, 250, 1.75),
        5: (560, y + 370, 1.05),
        6: (540, y + 240, 0.74),
    }
    cx, cy, z = cams.get(i, cams[6])
    u, el, dur = local(t, tl, i)
    if i == 3:  # yukarı hızlı pan (kesme yerine)
        a = tl.starts[3]
        py = car_y(f, a)
        x2, y2, z2 = 540, py + 170, 0.86
        p = sm(el / 0.5)
        cx, cy, z = x2 + (cx - x2) * p, y2 + (cy - y2) * p, z2 + (z - z2) * p
    elif i >= 1:  # kesme + hafif "punch-in"
        z *= 1 + 0.07 * (1 - sm(el / 0.28))
    z *= 1 + 0.035 * sm(u)  # yavaş itme
    return cx, cy, z


def w2s(cam, x, y):
    cx, cy, z = cam
    return 540 + (x - cx) * z, VC + (y - cy) * z


# ---------------------------------------------------------------- dünya parçaları
def ciz_kuyu(ctx, cam):
    cx, cy, z = cam
    top, bot = cy - VC / z - 50, cy + (H - VC) / z + 50
    col(ctx, SHAFT_BG, 1)
    ctx.rectangle(SHAFT_X0, max(ROOM_FLOOR, top), SHAFT_X1 - SHAFT_X0, bot - max(ROOM_FLOOR, top))
    ctx.fill()
    for x in (SHAFT_X0, SHAFT_X1):
        line(ctx, x, max(ROOM_FLOOR, top), x, bot, (40, 56, 86), 6)
    # raylar + cıvatalar
    for rx in (RAIL_L, RAIL_R):
        col(ctx, RAILC, 0.85)
        ctx.rectangle(rx - RAIL_W / 2, max(ROOM_FLOOR + 24, top), RAIL_W, bot - max(ROOM_FLOOR + 24, top))
        ctx.fill()
        col(ctx, (220, 230, 245), 0.35)
        ctx.rectangle(rx - 2, max(ROOM_FLOOR + 24, top), 4, bot - max(ROOM_FLOOR + 24, top))
        ctx.fill()
        k0 = int(max(ROOM_FLOOR, top) // 120)
        for k in range(k0, int(bot // 120) + 1):
            yy = k * 120
            if yy < ROOM_FLOOR + 40:
                continue
            side = -1 if rx == RAIL_L else 1
            line(ctx, rx + side * 8, yy, rx + side * 70, yy, (40, 56, 86), 6)  # duvar braketi
            col(ctx, (30, 42, 66), 1)
            ctx.arc(rx, yy, 4.5, 0, 2 * math.pi)
            ctx.fill()


def ciz_makine_dairesi(ctx, cam, t, tl, f, vurgu_gov):
    y = car_y(f, t)
    if cam[1] - VC / cam[2] > ROOM_FLOOR + 40:
        return
    # oda
    col(ctx, (14, 22, 40), 1)
    ctx.rectangle(SHAFT_X0 - 60, -200, SHAFT_X1 - SHAFT_X0 + 120, ROOM_FLOOR + 200)
    ctx.fill()
    col(ctx, (52, 68, 98), 1)
    ctx.rectangle(SHAFT_X0 - 60, ROOM_FLOOR, SHAFT_X1 - SHAFT_X0 + 120, 26)
    ctx.fill()
    # motor + tahrik kasnağı
    mv.round_rect(ctx, 300, 140, 150, 104, 14)
    col(ctx, (30, 44, 70), 1)
    ctx.fill_preserve()
    col(ctx, STEEL, 0.8)
    ctx.set_line_width(4)
    ctx.stroke()
    line(ctx, 450, 192, SHV_X - SHV_R + 10, 192, STEEL, 10, 0.8)
    ang = (y - Y0) / SHV_R
    col(ctx, STEEL, 0.9)
    ctx.set_line_width(8)
    ctx.arc(SHV_X, SHV_Y, SHV_R, 0, 2 * math.pi)
    ctx.stroke()
    for k in range(5):
        a = ang + k * 2 * math.pi / 5
        line(ctx, SHV_X, SHV_Y, SHV_X + math.cos(a) * (SHV_R - 8), SHV_Y + math.sin(a) * (SHV_R - 8), STEEL, 5, 0.6)
    # regülatör
    kilit = t >= f["lock"]
    gang = (min(y, f["ylock"]) - Y0) / GOV_R
    sp = cl(hiz(f, min(t, f["lock"])) / 300.0)
    renk = mv.HOT if kilit else mv.BLUE
    mv.glow(ctx, GOV_X, GOV_Y, 150, renk, 0.10 + 0.25 * vurgu_gov)
    col(ctx, (12, 20, 38), 1)
    ctx.arc(GOV_X, GOV_Y, GOV_R, 0, 2 * math.pi)
    ctx.fill_preserve()
    col(ctx, renk, 0.95)
    ctx.set_line_width(7)
    ctx.stroke()
    for k in range(2):  # uçan ağırlıklar
        a = gang + k * math.pi
        r = 10 + 22 * sp
        line(ctx, GOV_X, GOV_Y, GOV_X + math.cos(a) * r, GOV_Y + math.sin(a) * r, renk, 4, 0.9)
        col(ctx, renk, 1)
        ctx.arc(GOV_X + math.cos(a) * r, GOV_Y + math.sin(a) * r, 7, 0, 2 * math.pi)
        ctx.fill()
    col(ctx, mv.WHITE, 1)
    ctx.arc(GOV_X, GOV_Y, 6, 0, 2 * math.pi)
    ctx.fill()
    # kilit çenesi (ipin iki yanında)
    kp = sm((t - f["lock"]) / 0.12) if kilit else 0
    for side in (-1, 1):
        x = GROPE_X + side * (30 - 18 * kp)
        mv.round_rect(ctx, x - 10, CLAMP_Y - 24, 20, 48, 5)
        col(ctx, mv.HOT if kilit else STEEL, 1)
        ctx.fill()
    if kilit:
        mv.glow(ctx, GROPE_X, CLAMP_Y, 90, mv.HOT, 0.5 * (1 - sm((t - f["lock"]) / 0.6)))


def ciz_halatlar(ctx, t, tl, f, i, y):
    top = SHV_Y + SHV_R - 10
    bot = y - 30
    if i <= 1 or i == 2:
        p = sm(local(t, tl, 2)[1] / 0.6) if i == 2 else 0.0
    else:
        p = 1.0
    soluk = 1 - 0.75 * sm(local(t, tl, 6)[1] / 0.6) if i == 6 else 1.0
    cut = None
    if i == 0:
        tc = tl.starts[0] + 0.55 * tl.durs[0]
        if t >= tc:
            cut = sm((t - tc) / 0.15)
    if p < 1:  # tek kalın ip (sandığımız)
        a = (1 - p) * soluk
        if cut is None:
            segs = [(top, bot)]
        else:
            yc = Y0 - 85
            sway = 6 * math.sin(t * 9) * cut
            segs = [(top, yc - 30 * cut), (yc + 26 * cut, bot)]
            line(ctx, 540 + sway, yc + 26 * cut, 540, bot, STEEL, 16, a)
            line(ctx, 540, top, 540, yc - 30 * cut, STEEL, 16, a)
            segs = []
            for yy, dd in ((yc - 30 * cut, -1), (yc + 26 * cut, 1)):  # lif uçları
                for k in range(-2, 3):
                    line(ctx, 540 + k * 3, yy, 540 + k * 7, yy + dd * 14 * cut, (200, 210, 225), 2, a)
        for s0, s1 in segs:
            line(ctx, 540, s0, 540, s1, STEEL, 16, a)
            line(ctx, 536, s0, 536, s1, (210, 222, 240), 3, 0.5 * a)
    if p > 0:
        for k, x in enumerate(ROPES4):
            xx = 540 + (x - 540) * p
            line(ctx, xx, top, xx, bot, STEEL, 8, p * soluk)
            line(ctx, xx - 2, top, xx - 2, bot, (210, 222, 240), 2, 0.5 * p * soluk)


def ciz_regulator_ipi(ctx, cam, t, f, y):
    cx, cy, z = cam
    top, bot = max(GOV_Y, cy - VC / z - 50), min(SHAFT_BOTTOM, cy + (H - VC) / z + 50)
    for x in (GROPE_X, GOV_X + GOV_R):
        line(ctx, x, top, x, bot, (196, 170, 120), 5, 0.9)
    # hareketi gösteren işaretler (ip kilitlenince durur)
    pos = min(y, f["ylock"]) - Y0
    k0 = int((top - pos) // 60)
    for k in range(k0, int((bot - pos) // 60) + 2):
        yy = k * 60 + pos
        if top < yy < bot:
            line(ctx, GROPE_X - 6, yy, GROPE_X + 6, yy, (240, 220, 170), 3, 0.8)
        yy2 = k * 60 - pos
        if top < yy2 < bot:
            line(ctx, GOV_X + GOV_R - 6, yy2, GOV_X + GOV_R + 6, yy2, (240, 220, 170), 3, 0.5)


def fren_e(t, f):
    return sm((t - f["eng"]) / 0.35)


def ciz_kabin(ctx, t, tl, f, i, y, yuz):
    e = fren_e(t, f)
    # kabin gövdesi
    mv.round_rect(ctx, CAR_X0, y, CAR_W, CAR_H, 18)
    g = cairo.LinearGradient(0, y, 0, y + CAR_H)
    g.add_color_stop_rgba(0, 30 / 255, 48 / 255, 80 / 255, 0.95)
    g.add_color_stop_rgba(1, 16 / 255, 26 / 255, 48 / 255, 0.95)
    ctx.set_source(g)
    ctx.fill_preserve()
    col(ctx, mv.PALE, 0.9)
    ctx.set_line_width(5)
    ctx.stroke()
    # ışık
    mv.glow(ctx, 540, y + 40, 160, mv.YELLOW, 0.10)
    line(ctx, 470, y + 22, 610, y + 22, mv.YELLOW, 6, 0.7)
    # kapı çizgisi
    line(ctx, 540, y + 50, 540, y + CAR_H - 16, mv.PALE, 2, 0.25)
    # tavan kirişi + taban
    col(ctx, STEEL, 1)
    ctx.rectangle(CAR_X0 - 24, y - 30, CAR_W + 48, 28)
    ctx.fill()
    ctx.rectangle(CAR_X0 - 24, y + CAR_H, CAR_W + 48, 26)
    ctx.fill()
    # kılavuz pabuçları
    for yy in (y - 26, y + CAR_H - 6):
        col(ctx, (90, 108, 138), 1)
        ctx.rectangle(RAIL_L + RAIL_W / 2, yy, CAR_X0 - 24 - RAIL_L - RAIL_W / 2 + 2, 30)
        ctx.rectangle(CAR_X0 + CAR_W + 22, yy, RAIL_R - RAIL_W / 2 - (CAR_X0 + CAR_W + 22), 30)
        ctx.fill()
    # yolcu
    yolcu(ctx, 540, y + CAR_H - 8, yuz, t)
    # fren takozları (iki yanda)
    fy = y + CAR_H + 6
    for side, rx in ((-1, RAIL_L), (1, RAIL_R)):
        inner = rx - side * RAIL_W / 2
        hx = inner - side * 4
        # gövde
        col(ctx, (70, 86, 116), 1)
        bx = hx if side == 1 else hx - 46
        mv.round_rect(ctx, min(hx, hx - side * 46), fy - 96, 46, 120, 8)
        ctx.fill()
        # takoz (yukarı ve raya doğru kayar)
        wy = fy - 40 - 26 * e
        gap = 14 * (1 - e)
        x_in = inner - side * gap
        ctx.move_to(x_in, wy - 34)
        ctx.line_to(x_in, wy + 34)
        ctx.line_to(x_in - side * 26, wy + 34)
        ctx.line_to(x_in - side * 16, wy - 34)
        ctx.close_path()
        renk = mv.lerpc(STEEL, mv.HOT, e)
        col(ctx, renk, 1)
        ctx.fill()
        if e > 0.05:
            mv.glow(ctx, inner, wy, 70 + 40 * e, mv.HOT, 0.45 * e)
    # bağlantı kolu: pivot → regülatör ipi tutamağı
    pvx, pvy = CAR_X0 + CAR_W - 16, y + CAR_H + 14
    ay = y + CAR_H - 40 - 46 * e
    line(ctx, CAR_X0 + 10, pvy, pvx, pvy, mv.AMBER, 4, 0.6)  # senkron mil
    line(ctx, pvx, pvy, GROPE_X, ay, mv.AMBER, 9, 0.95)
    col(ctx, mv.AMBER, 1)
    ctx.arc(GROPE_X, ay, 9, 0, 2 * math.pi)
    ctx.fill()
    ctx.arc(pvx, pvy, 7, 0, 2 * math.pi)
    ctx.fill()


def yolcu(ctx, x, ayak, yuz, t):
    """Basit çöp adam: 'sakin', 'sok', 'dusunen', 'mutlu'."""
    hy = ayak - 200
    w = 7
    col(ctx, mv.WHITE, 1)
    ctx.set_line_width(w)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    # gövde + bacaklar
    ctx.move_to(x, hy + 40); ctx.line_to(x, ayak - 80)
    ctx.move_to(x, ayak - 80); ctx.line_to(x - 26, ayak)
    ctx.move_to(x, ayak - 80); ctx.line_to(x + 26, ayak)
    # kollar
    sh = hy + 64
    if yuz == "sok":
        ctx.move_to(x, sh); ctx.line_to(x - 44, sh - 50)
        ctx.move_to(x, sh); ctx.line_to(x + 44, sh - 50)
    elif yuz == "dusunen":
        ctx.move_to(x, sh); ctx.line_to(x + 30, sh + 26); ctx.line_to(x + 14, hy + 26)
        ctx.move_to(x, sh); ctx.line_to(x - 30, sh + 54)
    elif yuz == "mutlu":
        ctx.move_to(x, sh); ctx.line_to(x - 46, sh - 44)
        ctx.move_to(x, sh); ctx.line_to(x + 40, sh + 46)
    else:
        ctx.move_to(x, sh); ctx.line_to(x - 30, sh + 56)
        ctx.move_to(x, sh); ctx.line_to(x + 30, sh + 56)
    ctx.stroke()
    # kafa
    col(ctx, (24, 38, 66), 1)
    ctx.arc(x, hy, 38, 0, 2 * math.pi)
    ctx.fill_preserve()
    col(ctx, mv.WHITE, 1)
    ctx.set_line_width(6)
    ctx.stroke()
    # yüz
    er = 7 if yuz == "sok" else 4.5
    blink = 1 if (t % 3.1) > 0.12 else 0.2
    for dx in (-13, 13):
        ctx.save()
        ctx.translate(x + dx, hy - 6)
        ctx.scale(1, blink)
        ctx.arc(0, 0, er, 0, 2 * math.pi)
        ctx.restore()
        ctx.fill()
    ctx.set_line_width(4)
    if yuz == "sok":
        ctx.arc(x, hy + 17, 8, 0, 2 * math.pi)
        ctx.stroke()
    elif yuz == "mutlu":
        ctx.arc(x, hy + 6, 15, 0.15 * math.pi, 0.85 * math.pi)
        ctx.stroke()
    elif yuz == "dusunen":
        ctx.move_to(x - 10, hy + 18); ctx.line_to(x + 10, hy + 14)
        ctx.stroke()
    else:
        ctx.move_to(x - 9, hy + 16); ctx.line_to(x + 9, hy + 16)
        ctx.stroke()


def ciz_kivilcim(ctx, t, f):
    eng, stop = f["eng"], f["stop"] + 0.2
    if not (eng < t < stop + 0.5):
        return
    for side, rx in ((-1, RAIL_L), (1, RAIL_R)):
        inner = rx - side * RAIL_W / 2
        rnd = random.Random(7 + side)
        for k in range(70):
            tb = eng + (stop - eng) * k / 70
            age = t - tb
            if not (0 <= age < 0.45):
                rnd.random(); rnd.random(); continue
            vx = -side * (120 + 260 * rnd.random())
            vy = -(80 + 320 * rnd.random())
            yb = car_y(f, tb) + CAR_H + 6 - 66
            x = inner + vx * age
            yy = yb + vy * age + 1100 * age * age
            a = 1 - age / 0.45
            c = mv.lerpc(mv.YELLOW, mv.HOT, age / 0.45)
            line(ctx, x, yy, x - vx * 0.03, yy - (vy + 2200 * age) * 0.03, c, 4, a)
    # rayda sürtünme izi
    y_eng = car_y(f, eng) + CAR_H - 60
    y_now = car_y(f, min(t, f["stop"])) + CAR_H - 60
    for rx in (RAIL_L, RAIL_R):
        line(ctx, rx, y_eng, rx, y_now, mv.HOT, 5, 0.55)


# ---------------------------------------------------------------- ekran katmanları
def etiket(ctx, x, y, yazi, a, renk=None, ok=None):
    if a <= 0.01:
        return
    renk = renk or mv.PALE
    mv.set_font(ctx, 34)
    w = mv.text_w(ctx, yazi)
    if ok:
        line(ctx, x, y, ok[0], ok[1], renk, 4, 0.8 * a)
        col(ctx, renk, a)
        ctx.arc(ok[0], ok[1], 7, 0, 2 * math.pi)
        ctx.fill()
    mv.round_rect(ctx, x - w / 2 - 22, y - 34, w + 44, 58, 29)
    col(ctx, (8, 14, 28), 0.88 * a)
    ctx.fill_preserve()
    col(ctx, renk, 0.9 * a)
    ctx.set_line_width(3)
    ctx.stroke()
    col(ctx, renk, a)
    ctx.move_to(x - w / 2, y + 6)
    ctx.show_text(yazi)


def ciz_gosterge(ctx, x, y, r, oran, a, kilit):
    if a <= 0.01:
        return
    mv.round_rect(ctx, x - r - 30, y - r - 30, 2 * r + 60, r + 110, 26)
    col(ctx, (8, 14, 28), 0.9 * a)
    ctx.fill()
    for k in range(40):
        u0, u1 = k / 40, (k + 1) / 40
        c = mv.BLUE if u0 < 0.55 else (mv.AMBER if u0 < 0.78 else mv.HOT)
        col(ctx, c, (0.9 if u0 <= oran else 0.22) * a)
        ctx.set_line_width(16)
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        ctx.arc(x, y, r, math.pi + u0 * math.pi + 0.01, math.pi + u1 * math.pi - 0.01)
        ctx.stroke()
    ang = math.pi + oran * math.pi
    line(ctx, x, y, x + math.cos(ang) * (r - 26), y + math.sin(ang) * (r - 26), mv.WHITE, 6, a)
    col(ctx, mv.WHITE, a)
    ctx.arc(x, y, 9, 0, 2 * math.pi)
    ctx.fill()
    mv.draw_text_center(ctx, "KİLİT!" if kilit else "HIZ", x, y + 58, 34, mv.HOT if (kilit or oran > 0.78) else mv.PALE, a)


def makas(ctx, x, y, acik, a, olcek=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(olcek, olcek)
    for s in (-1, 1):
        ctx.save()
        ctx.rotate(s * acik)
        ctx.move_to(0, 0)
        ctx.line_to(-150, -9 * s)
        ctx.line_to(-150, 3 * s)
        ctx.close_path()
        col(ctx, (225, 232, 242), a)
        ctx.fill()
        line(ctx, 0, 0, 70, 22 * s, mv.HOT, 12, a)
        col(ctx, mv.HOT, a)
        ctx.set_line_width(9)
        ctx.arc(96, 30 * s, 26, 0, 2 * math.pi)
        ctx.stroke()
        ctx.restore()
    col(ctx, mv.WHITE, a)
    ctx.arc(0, 0, 7, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def yazi_cizgili(ctx, s, cx, y, size, renk, a=1.0, kontur=12):
    mv.set_font(ctx, size)
    w = mv.text_w(ctx, s)
    ctx.move_to(cx - w / 2, y)
    ctx.text_path(s)
    col(ctx, (4, 7, 14), 0.95 * a)
    ctx.set_line_width(kontur)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    col(ctx, renk, a)
    ctx.fill()


def ciz_kanca(ctx, t, tl):
    u, el, dur = local(t, tl, 0)
    satirlar = mv.HOOK_WORDS or [("İPİ KOPSA BİLE", "WHITE"), ("DÜŞMEZSİN", "HOT"), ("NEDEN?", "YELLOW")]
    boy = [64, 112, 86]
    yy = [330, 452, 548]
    for k, (s, c) in enumerate(satirlar[:3]):
        bas = 0.0 if k < 2 else 0.80
        a = sm((u - bas) / 0.08) if k == 2 else sm(el / 0.15 + 0.4 - 0.3 * k)
        pop = 1 + 0.25 * (1 - sm((u - bas) / 0.1)) if k == 2 else 1
        ctx.save()
        ctx.translate(540, yy[k])
        ctx.scale(pop, pop)
        ctx.translate(-540, -yy[k])
        yazi_cizgili(ctx, s, 540, yy[k], boy[k], mv.color(c), a, 14)
        ctx.restore()


def kelime_altyazi(ctx, t, tl):
    """Referanslardaki yapı: 1-2 kelimelik büyük, konturlu parçalar; aktif kelime sarı."""
    i = tl.idx(t)
    if i == 0:
        return
    a0, b0 = tl.starts[i], tl.starts[i + 1]
    kel = mv.SENTENCES[i].split()
    parcalar, cur = [], []
    for w in kel:
        if cur and (len(cur) >= 2 or len(" ".join(cur + [w])) > 13 or cur[-1][-1] in ".?!,;:"):
            parcalar.append(cur)
            cur = []
        cur.append(w)
    if cur:
        parcalar.append(cur)
    toplam = sum(len(w) + 2 for w in kel)
    sinir, acc = [], 0
    for p in parcalar:
        sinir.append(acc / toplam)
        acc += sum(len(w) + 2 for w in p)
    sinir.append(1.0)
    u = cl((t - a0) / max(b0 - a0 - 0.2, 0.3))
    j = max(k for k in range(len(parcalar)) if sinir[k] <= u + 1e-9)
    p = parcalar[j]
    pj0, pj1 = sinir[j], sinir[j + 1]
    yerel = (u - pj0) / max(pj1 - pj0, 1e-6)
    tbas = a0 + pj0 * (b0 - a0 - 0.2)
    pop = 1 + 0.12 * (1 - sm((t - tbas) / 0.12))
    size = 92
    mv.set_font(ctx, size)
    tam = " ".join(p)
    while mv.text_w(ctx, tam) > 960 and size > 60:
        size -= 4
        mv.set_font(ctx, size)
    w_tam = mv.text_w(ctx, tam)
    y = 1330
    ctx.save()
    ctx.translate(540, y - size * 0.35)
    ctx.scale(pop, pop)
    ctx.translate(-540, -(y - size * 0.35))
    x = 540 - w_tam / 2
    kc = sum(len(w) for w in p)
    acc = 0
    for w in p:
        aktif = yerel >= acc / kc
        acc += len(w)
        mv.set_font(ctx, size)
        ctx.move_to(x, y)
        ctx.text_path(w)
        col(ctx, (4, 7, 14), 0.95)
        ctx.set_line_width(14)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
        col(ctx, mv.YELLOW if aktif and (w is p[-1] or yerel < acc / kc) else mv.WHITE, 1)
        ctx.fill()
        x += mv.text_w(ctx, w + " ")
    ctx.restore()


def vinyet(ctx):
    g = cairo.LinearGradient(0, 0, 0, 330)
    g.add_color_stop_rgba(0, mv.BG1[0] / 255, mv.BG1[1] / 255, mv.BG1[2] / 255, 0.96)
    g.add_color_stop_rgba(1, mv.BG1[0] / 255, mv.BG1[1] / 255, mv.BG1[2] / 255, 0)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, 330)
    ctx.fill()
    g = cairo.LinearGradient(0, 1160, 0, 1520)
    g.add_color_stop_rgba(0, mv.BG2[0] / 255, mv.BG2[1] / 255, mv.BG2[2] / 255, 0)
    g.add_color_stop_rgba(1, mv.BG2[0] / 255, mv.BG2[1] / 255, mv.BG2[2] / 255, 1)
    ctx.set_source(g)
    ctx.rectangle(0, 1160, W, 360)
    ctx.fill()
    col(ctx, mv.BG2, 1)
    ctx.rectangle(0, 1519, W, H - 1519)
    ctx.fill()


# ---------------------------------------------------------------- 1854 sahnesi
def sahne_1854(ctx, t, tl):
    i = len(tl.durs) - 1
    u, el, dur = local(t, tl, i)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, SEPIA1[0] / 255, SEPIA1[1] / 255, SEPIA1[2] / 255)
    g.add_color_stop_rgb(1, SEPIA2[0] / 255, SEPIA2[1] / 255, SEPIA2[2] / 255)
    ctx.set_source(g)
    ctx.paint()
    krem = (238, 214, 170)
    koyu = (16, 10, 6)
    mv.glow(ctx, 540, 640, 520, krem, 0.16)
    yazi_cizgili(ctx, "1854", 540, 470, 150, krem, 0.18 * sm(el / 0.4), 0)
    # kule
    for x in (380, 700):
        col(ctx, koyu, 1)
        ctx.rectangle(x - 14, 330, 28, 860)
        ctx.fill()
    for k in range(4):
        yy = 380 + k * 190
        line(ctx, 380, yy, 700, yy + 160, koyu, 8)
        line(ctx, 700, yy, 380, yy + 160, koyu, 8)
    line(ctx, 330, 330, 750, 330, koyu, 26, cap=cairo.LINE_CAP_BUTT)
    # ip kesilir, platform biraz düşüp durur
    tc = 0.58 * dur
    kes = sm((el - tc) / 0.12)
    dus = 26 * sm((el - tc) / 0.25)
    pf = 820 + dus
    if el < tc:
        line(ctx, 540, 330, 540, pf - 150, krem, 6, 0.9)
    else:
        line(ctx, 540, 330, 540, 500 - 60 * kes, krem, 6, 0.9)
        line(ctx, 540, 520 + 40 * kes, 540, pf - 150, krem, 6, 0.9 * (1 - kes))
        mv.glow(ctx, 540, 510, 120, (255, 240, 200), 0.6 * (1 - sm((el - tc) / 0.4)))
    # platform
    col(ctx, koyu, 1)
    ctx.rectangle(400, pf, 280, 22)
    ctx.fill()
    line(ctx, 410, pf, 540, pf - 150, koyu, 4)
    line(ctx, 670, pf, 540, pf - 150, koyu, 4)
    # silindir şapkalı adam (siluet), kollar açık
    x, ay = 560, pf
    col(ctx, koyu, 1)
    ctx.set_line_width(16)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(x, ay - 4); ctx.line_to(x - 6, ay - 90)
    ctx.move_to(x, ay - 4); ctx.line_to(x + 14, ay - 90)
    ctx.stroke()
    mv.round_rect(ctx, x - 26, ay - 190, 52, 110, 16)
    ctx.fill()
    ctx.set_line_width(12)
    kol = 0.6 + 0.25 * sm((el - tc) / 0.3)
    for s in (-1, 1):
        ctx.move_to(x + s * 20, ay - 175)
        ctx.line_to(x + s * 80, ay - 175 - 70 * kol)
    ctx.stroke()
    ctx.arc(x, ay - 215, 26, 0, 2 * math.pi)
    ctx.fill()
    ctx.rectangle(x - 22, ay - 290, 44, 62)
    ctx.rectangle(x - 36, ay - 236, 72, 10)
    ctx.fill()
    # kalabalık
    rnd = random.Random(3)
    for k in range(26):
        hx = 40 + k * 40 + rnd.uniform(-8, 8)
        hy = 1130 + rnd.uniform(-20, 20)
        col(ctx, koyu, 1)
        ctx.arc(hx, hy, 24, 0, 2 * math.pi)
        ctx.fill()
        ctx.rectangle(hx - 34, hy + 18, 68, 300)
        ctx.fill()
        if rnd.random() < 0.35:
            ctx.rectangle(hx - 15, hy - 62, 30, 44)
            ctx.rectangle(hx - 26, hy - 24, 52, 8)
            ctx.fill()
    # karar → CTA
    kar = sm((u - 0.76) / 0.08)
    col(ctx, (6, 4, 2), 0.7 * kar)
    ctx.paint()
    if kar > 0.01:
        ta = kar
        mv.round_rect(ctx, 150, 520, 780, 400, 48)
        col(ctx, (12, 20, 38), 0.94 * ta)
        ctx.fill_preserve()
        col(ctx, mv.BLUE, 0.8 * ta)
        ctx.set_line_width(5)
        ctx.stroke()
        mv.draw_text_center(ctx, mv.CTA["label"], 540, 650, 44, mv.PALE, ta)
        mv.draw_text_center(ctx, mv.CTA["line1"], 540, 760, 78, mv.WHITE, ta)
        mv.draw_text_center(ctx, mv.CTA["line2"], 540, 860, 78, mv.BLUE, ta)


# ---------------------------------------------------------------- kare
def draw_frame(ctx, t, tl, modul):
    global mv
    mv = modul
    i = tl.idx(t)
    son = len(tl.durs) - 1
    if i == son:
        sahne_1854(ctx, t, tl)
        mv.draw_header(ctx, t, tl, 1.0)
        kelime_altyazi(ctx, t, tl)
        return
    f = fizik(tl)
    col(ctx, mv.BG1, 1)
    ctx.paint()
    y = car_y(f, t)
    cam = kamera(i, t, tl, f)
    u, el, dur = local(t, tl, i)
    # sarsıntı (kanca: ip kesilince)
    sx = sy = 0
    tc = tl.starts[0] + 0.55 * tl.durs[0]
    if i == 0 and t > tc:
        k = 1 - sm((t - tc) / 0.45)
        sx, sy = 14 * k * math.sin(t * 93), 10 * k * math.cos(t * 71)
    if i == 5 and f["eng"] < t < f["stop"]:
        k = 1 - sm((t - f["eng"]) / (f["stop"] - f["eng"]))
        sx, sy = 6 * k * math.sin(t * 87), 6 * k * math.cos(t * 61)
    ctx.save()
    ctx.translate(540 + sx, VC + sy)
    ctx.scale(cam[2], cam[2])
    ctx.translate(-cam[0], -cam[1])
    ciz_kuyu(ctx, cam)
    ciz_makine_dairesi(ctx, cam, t, tl, f, 1.0 if i in (3, 4) else 0.0)
    ciz_regulator_ipi(ctx, cam, t, f, y)
    ciz_halatlar(ctx, t, tl, f, i, y)
    yuz = {0: "sok" if t > tc else "sakin", 1: "dusunen", 2: "sakin", 5: "sok", 6: "mutlu"}.get(i, "sakin")
    ciz_kabin(ctx, t, tl, f, i, y, yuz)
    ciz_kivilcim(ctx, t, f)
    ctx.restore()
    vinyet(ctx)
    # ekran katmanları
    if i == 0:
        hx, hy = w2s(cam, 540, Y0 - 85)
        if t < tc:
            yak = sm(el / (0.55 * dur))
            makas(ctx, hx + 40 + 380 * (1 - yak), hy, 0.32 * (0.5 + 0.5 * math.cos(el * 9)) + 0.05, 1.0)
        else:
            k = sm((t - tc) / 0.3)
            makas(ctx, hx + 40 + 120 * k, hy - 40 * k, 0.02, 1 - k)
            col(ctx, (255, 90, 70), 0.45 * (1 - sm((t - tc) / 0.25)))
            ctx.paint()
        ciz_kanca(ctx, t, tl)
    elif i == 1:
        a = sm(el / 0.3)
        x, yy = w2s(cam, 540, y - 260)
        yazi_cizgili(ctx, "?", x + 150, yy + 60, 190, mv.YELLOW, a, 14)
        etiket(ctx, x - 190, yy + 10, "TEK İP?", a)
    elif i == 2:
        a = sm((el - 0.5) / 0.3)
        x, yy = w2s(cam, 570, y - 220)
        etiket(ctx, 540, yy - 60, "BİRDEN FAZLA ÇELİK HALAT", a, ok=(x, yy))
    elif i == 3:
        a = sm((el - 0.55) / 0.3)
        gx, gy = w2s(cam, GOV_X, GOV_Y)
        etiket(ctx, 540, gy + 230, "HIZ REGÜLATÖRÜ", a, mv.BLUE, ok=(gx - 20, gy + 50))
        sx2, sy2 = w2s(cam, SHV_X, SHV_Y)
        etiket(ctx, sx2, sy2 - 140, "MOTOR", 0.7 * a)
    elif i == 4:
        oran = cl(hiz(f, t) / (f["vmax"] * 1.02))
        ciz_gosterge(ctx, 860, 1060, 110, oran, sm(el / 0.3), t >= f["lock"])
        if t >= f["lock"]:
            k = sm((t - f["lock"]) / 0.15)
            cx_, cy_ = w2s(cam, GROPE_X, CLAMP_Y)
            ctx.save()
            ctx.translate(cx_ - 210, cy_ + 40)
            ctx.scale(0.8 + 0.4 * k, 0.8 + 0.4 * k)
            ctx.rotate(-0.12)
            yazi_cizgili(ctx, "KLİK!", 0, 0, 90, mv.HOT, k, 14)
            ctx.restore()
    elif i == 5:
        a = sm((el - 0.2) / 0.3)
        wx, wy = w2s(cam, RAIL_L + 10, y + CAR_H - 30)
        etiket(ctx, 300, wy + 190, "FREN TAKOZU", a, mv.HOT, ok=(wx, wy + 20))
        rx, ry = w2s(cam, RAIL_R, y + CAR_H + 160)
        etiket(ctx, 850, ry + 40, "RAY", a, ok=(rx, ry))
        # hız çizgileri (hızlı inerken)
        hz = cl(hiz(f, t) / 300.0)
        for k in range(10):
            xx = 120 + k * 95
            yy = (t * 1900 + k * 173) % 1300 - 100
            line(ctx, xx, yy, xx, yy + 120 * hz, mv.PALE, 3, 0.25 * hz)
    mv.draw_header(ctx, t, tl, 1.0)
    kelime_altyazi(ctx, t, tl)
