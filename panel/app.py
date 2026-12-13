#!/usr/bin/env python3
"""YouTube yönetim paneli — sadece bu bilgisayarda (127.0.0.1) çalışır.

Çalıştır:  python panel/app.py   →   http://127.0.0.1:8765
Kurallar: dış servis yok (isteğe bağlı YouTube API yüklemesi hariç), dosya silinmez,
tarayıcı otomasyonu yok.
"""
import contextlib, csv, datetime as dt, io, json, re, sqlite3, subprocess, sys, threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
import ajanlar, analiz, youtube_api  # noqa: E402

HOST, PORT = "127.0.0.1", 8765
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KANALLAR = ROOT / "Kanallar"

DURUMLAR = ["fikir", "senaryo", "uretildi", "yuklemeye_hazir", "yuklendi", "yayinlandi"]
OZGUNLUK = {
    "senaryo_ozgun": "Senaryo özgün (başka bir videodan metin alınmadı)",
    "sadece_yapi": "Referanstan sadece yapı alındı (görüntü, ses, metin değil)",
    "ses_benim": "Ses benim (kendi kaydım)",
    "kalip_tekrar_yok": "Bu konu daha önce aynı kalıpla yapılmadı",
}
YUKLEME_ADIMLARI = [
    "Studio → Oluştur → Video yükle → mp4'ü seç",
    "Başlık ve açıklamayı yapıştır",
    "Kitle: Hayır, çocuklara yönelik değil",
    "Oynatma listesini seç",
    "Daha fazla göster → Etiketleri yapıştır; dil Türkçe, kategori Bilim ve Teknoloji",
    "Görünürlük: Gizli (önce kontrol) ya da Planla → yayın tarihi/saati",
    "Yükleme bitince video linkini kopyala → aşağıda 'Yüklendi'",
]
ETIKETLER = ["kanca", "tempo", "gorsel", "ses"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS videolar(
  id TEXT PRIMARY KEY, baslik TEXT, durum TEXT DEFAULT 'fikir', plan_tarih TEXT, plan_saat TEXT,
  aciklama TEXT, etiketler TEXT, oynatma_listesi TEXT, ozgunluk TEXT DEFAULT '{}',
  video_id TEXT, url TEXT, yayin_tarihi TEXT, guncelleme TEXT);
CREATE TABLE IF NOT EXISTS puanlar(
  id INTEGER PRIMARY KEY, video TEXT, dosya TEXT, yildiz INTEGER, etiketler TEXT, notlar TEXT, tarih TEXT);
CREATE TABLE IF NOT EXISTS kanca_testleri(
  id INTEGER PRIMARY KEY, video TEXT, konu TEXT, secenekler TEXT, secilen INTEGER, neden TEXT, tarih TEXT);
CREATE TABLE IF NOT EXISTS performans(
  id INTEGER PRIMARY KEY, video TEXT, tarih TEXT, kaynak TEXT, goruntulenme INTEGER,
  ort_izlenme_yuzde REAL, ort_izlenme_sn REAL, izleyen_yuzde REAL, begeni INTEGER, yorum INTEGER,
  abone INTEGER, notlar TEXT);
CREATE TABLE IF NOT EXISTS tutma(id INTEGER PRIMARY KEY, video TEXT, tarih TEXT, dosya TEXT, noktalar TEXT);
CREATE TABLE IF NOT EXISTS yapilacaklar(id INTEGER PRIMARY KEY, metin TEXT, yapildi INTEGER DEFAULT 0, tarih TEXT);
CREATE TABLE IF NOT EXISTS ayarlar(anahtar TEXT PRIMARY KEY, deger TEXT);
CREATE TABLE IF NOT EXISTS takvim_el(id INTEGER PRIMARY KEY, tarih TEXT, saat TEXT, baslik TEXT, eklendi TEXT);
"""

app = FastAPI(title="YouTube Yönetim Paneli")
_yukleme_kilidi = threading.Lock()  # aynı anda tek API yüklemesi


@app.middleware("http")
async def sadece_yerel(request: Request, call_next):
    """Sadece bu bilgisayardan gelen istekler; başka sitelerden gelen POST'lar reddedilir."""
    izinli = (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
    if request.headers.get("host", "") not in izinli:
        return JSONResponse({"detail": "Sadece yerel erişim"}, status_code=403)
    if request.method != "GET":
        origin = request.headers.get("origin")
        if origin and origin not in {"http://" + h for h in izinli}:
            return JSONResponse({"detail": "Yabancı kaynaktan istek reddedildi"}, status_code=403)
    yanit = await call_next(request)
    if not request.url.path.startswith("/api/"):
        yanit.headers["Cache-Control"] = "no-cache"  # panel güncellenince tarayıcı eski app.js/style.css'i göstermesin
    return yanit


# ---------------------------------------------------------------- yardımcılar
def simdi():
    return dt.datetime.now().isoformat(timespec="seconds")


def kanallar():
    out = []
    if KANALLAR.exists():
        for d in sorted(KANALLAR.iterdir()):
            if d.is_dir() and not d.name.startswith("_") and (d / "CLAUDE.md").exists():
                m = re.search(r"^# Kanal:\s*(.+)$", (d / "CLAUDE.md").read_text(encoding="utf-8"), re.M)
                out.append({"id": d.name, "ad": m.group(1).strip() if m else d.name})
    return out


def kdir(k):
    if k not in {x["id"] for x in kanallar()}:
        raise HTTPException(404, "Kanal bulunamadı")
    d = KANALLAR / k
    for s in ("kanal", "fikirler", "videolar", "analiz/veriler", "analiz/raporlar", "referans", "isler"):
        (d / s).mkdir(parents=True, exist_ok=True)
    return d


def icinde(base: Path, p: Path) -> Path:
    p, base = p.resolve(), base.resolve()
    if p != base and base not in p.parents:
        raise HTTPException(403, "Kanal klasörü dışında")
    return p


@contextlib.contextmanager
def db(k):
    c = sqlite3.connect(kdir(k) / "panel.db")
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    if "plan_kilit" not in {r[1] for r in c.execute("PRAGMA table_info(videolar)")}:
        c.execute("ALTER TABLE videolar ADD COLUMN plan_kilit INTEGER DEFAULT 0")  # 1 = tarihi kullanıcı verdi, otomatik plan dokunmaz
    try:
        yield c
        c.commit()
    finally:
        c.close()


def oku(p: Path):
    return p.read_text(encoding="utf-8") if p.exists() else ""


def mp4ler(k, v):
    d = icinde(kdir(k) / "videolar", kdir(k) / "videolar" / v)
    return sorted(x.name for x in d.glob("*.mp4") if not re.search(r"_(p1|p2|silent)\.mp4$", x.name))


def baslik_oku(p: Path):
    m = re.search(r"^#\s*\d*\s*[—-]?\s*(.+)$", oku(p / "senaryo.md"), re.M)
    return m.group(1).strip() if m else p.name


def paket_oku(p: Path):
    t = oku(p / "paket.md")
    baslik = re.search(r"\|\s*\*\*(.+?)\*\*\s*⭐", t)
    blok = re.search(r"## Açıklama\s*```\s*\n(.*?)```", t, re.S)
    aciklama = blok.group(1).strip() if blok else ""
    etiket = ", ".join(re.findall(r"#(\w+)", aciklama))
    return {"baslik": baslik.group(1).strip() if baslik else "", "aciklama": aciklama, "etiketler": etiket}


def senkron(k, c):
    """videolar/ klasörlerini veritabanıyla eşitle (yeni klasör → kayıt; mp4 geldiyse durum ilerler)."""
    # YouTube'a yüklenmiş videolar (YouTube'daki gibi): planlanan gün+saat gelmediyse "planlandı" (yuklendi), gelince "yayınlandı"
    simdi_dk = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    c.execute("UPDATE videolar SET yayin_tarihi=plan_tarih, durum=CASE WHEN plan_tarih || ' ' || COALESCE(plan_saat, '00:00') <= ? "
              "THEN 'yayinlandi' ELSE 'yuklendi' END "
              "WHERE url IS NOT NULL AND plan_tarih IS NOT NULL AND durum IN ('yuklendi','yayinlandi')", (simdi_dk,))
    for p in sorted((kdir(k) / "videolar").iterdir()):
        if not p.is_dir():
            continue
        var_mp4 = bool(mp4ler(k, p.name))
        r = c.execute("SELECT durum FROM videolar WHERE id=?", (p.name,)).fetchone()
        if not r:
            durum = "uretildi" if var_mp4 else ("senaryo" if (p / "senaryo.md").exists() else "fikir")
            pk = paket_oku(p)
            c.execute("INSERT INTO videolar(id,baslik,durum,aciklama,etiketler,guncelleme) VALUES(?,?,?,?,?,?)",
                      (p.name, pk["baslik"] or baslik_oku(p), durum, pk["aciklama"], pk["etiketler"], simdi()))
        elif var_mp4 and r["durum"] in ("fikir", "senaryo"):
            c.execute("UPDATE videolar SET durum='uretildi', guncelleme=? WHERE id=?", (simdi(), p.name))
    # klasörü kaldırılan (ör. _arsiv/'e taşınan) videolar silinmez, arşiv durumuna alınıp listelerden gizlenir
    klasorler = {p.name for p in (kdir(k) / "videolar").iterdir() if p.is_dir()}
    for r in c.execute("SELECT id FROM videolar WHERE durum!='arsiv'").fetchall():
        if r["id"] not in klasorler:
            c.execute("UPDATE videolar SET durum='arsiv', plan_tarih=NULL, plan_saat=NULL, guncelleme=? WHERE id=?",
                      (simdi(), r["id"]))


def video_al(c, v):
    r = c.execute("SELECT * FROM videolar WHERE id=?", (v,)).fetchone()
    if not r:
        raise HTTPException(404, "Video bulunamadı")
    return dict(r)


def son_perf(c, v):
    r = c.execute("SELECT * FROM performans WHERE video=? ORDER BY tarih DESC, id DESC LIMIT 1", (v,)).fetchone()
    return dict(r) if r else None


def video_ozet(k, c, r):
    r = dict(r)
    r["ozgunluk"] = json.loads(r.get("ozgunluk") or "{}")
    r["dosyalar"] = mp4ler(k, r["id"]) if (kdir(k) / "videolar" / r["id"]).is_dir() else []
    p = c.execute("SELECT AVG(yildiz) a, COUNT(*) n FROM puanlar WHERE video=?", (r["id"],)).fetchone()
    r["puan_ort"], r["puan_sayi"] = (round(p["a"], 2) if p["a"] else None), p["n"]
    r["son_perf"] = son_perf(c, r["id"])
    return r


def sayi(s):
    """'1.234', '12,5', '45%', '0:00:23' → sayı."""
    s = str(s or "").strip().replace("%", "").replace(" ", "")
    if not s or s in ("-", "—"):
        return None
    if re.fullmatch(r"\d+:\d{2}(:\d{2})?", s):
        parts = [int(x) for x in s.split(":")]
        return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def csv_satirlari(raw: bytes):
    t = raw.decode("utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(t[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return list(csv.reader(io.StringIO(t), dialect))


def havuz_oku(k):
    out = []
    for line in oku(kdir(k) / "fikirler" / "havuz.md").splitlines():
        m = re.match(r"^\|\s*(\d+)\s*\|(.*)\|\s*$", line)
        if m:
            cells = [x.strip() for x in m.group(2).split("|")]
            out.append({"no": m.group(1), "fikir": cells[0] if cells else "",
                        "aci": cells[1] if len(cells) > 1 else "",
                        "baglanti": cells[2] if len(cells) > 2 else "",
                        "durum": cells[3] if len(cells) > 3 else ""})
    return out


# ---------------------------------------------------------------- kanal + ana sayfa
@app.get("/api/kanallar")
def api_kanallar():
    return kanallar()


@app.get("/api/{k}/ana")
def api_ana(k: str):
    d = kdir(k)
    bugun = dt.date.today()
    pzt = bugun - dt.timedelta(days=bugun.weekday())
    gunler = [pzt + dt.timedelta(days=i) for i in range(7)]
    with db(k) as c:
        senkron(k, c)
        vids = [video_ozet(k, c, r) for r in c.execute("SELECT * FROM videolar WHERE durum!='arsiv' ORDER BY id")]
        todos = [dict(r) for r in c.execute("SELECT * FROM yapilacaklar ORDER BY yapildi, id DESC")]
    ad = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
    hafta = [{"tarih": g.isoformat(), "ad": ad[i], "bugun": g == bugun,
              "videolar": [v for v in vids if v["plan_tarih"] == g.isoformat()]} for i, g in enumerate(gunler)]
    yayinda = [v for v in vids if v["durum"] == "yayinlandi"]
    durum_md = d / "kanal" / "durum.md"
    return {"hafta": hafta, "yapilacaklar": todos,
            "son_videolar": sorted(yayinda, key=lambda v: v["yayin_tarihi"] or "", reverse=True)[:5],
            "sayac": {s: sum(1 for v in vids if v["durum"] == s) for s in DURUMLAR},
            "durum_md": oku(durum_md) if durum_md.exists() else None}


@app.post("/api/{k}/yapilacak")
def api_todo_ekle(k: str, body: dict):
    metin = (body.get("metin") or "").strip()
    if not metin:
        raise HTTPException(400, "Boş görev")
    with db(k) as c:
        c.execute("INSERT INTO yapilacaklar(metin,tarih) VALUES(?,?)", (metin, simdi()))
    return {"ok": True}


@app.post("/api/{k}/yapilacak/{i}")
def api_todo_isaretle(k: str, i: int, body: dict):
    with db(k) as c:
        c.execute("UPDATE yapilacaklar SET yapildi=? WHERE id=?", (1 if body.get("yapildi") else 0, i))
    return {"ok": True}


# ---------------------------------------------------------------- videolar
@app.get("/api/{k}/videolar")
def api_videolar(k: str):
    with db(k) as c:
        senkron(k, c)
        out = []
        for r in c.execute("SELECT * FROM videolar WHERE durum!='arsiv' ORDER BY id"):
            v = video_ozet(k, c, r)
            v["puanlar"] = [dict(p) for p in c.execute(
                "SELECT * FROM puanlar WHERE video=? ORDER BY id DESC", (v["id"],))]
            out.append(v)
    return {"videolar": out, "ozgunluk": OZGUNLUK, "etiketler": ETIKETLER, "durumlar": DURUMLAR}


@app.get("/api/{k}/video/{v}")
def api_video(k: str, v: str):
    with db(k) as c:
        senkron(k, c)
        r = video_ozet(k, c, video_al(c, v))
    vd = kdir(k) / "videolar" / v
    r["tam_yollar"] = [str((vd / f).resolve()) for f in r["dosyalar"]]
    r["klasor"] = str(vd.resolve())
    r["adimlar"] = YUKLEME_ADIMLARI
    r["ozgunluk_maddeleri"] = OZGUNLUK
    r["api"] = youtube_api.durum(k)
    r["paket"] = json_oku(vd / "paket.json")
    return r


ALANLAR = ("baslik", "aciklama", "etiketler", "oynatma_listesi", "plan_tarih", "plan_saat")


@app.post("/api/{k}/video/{v}")
def api_video_guncelle(k: str, v: str, body: dict):
    with db(k) as c:
        video_al(c, v)
        for a in ALANLAR:
            if a in body:
                c.execute(f"UPDATE videolar SET {a}=?, guncelleme=? WHERE id=?", (body[a] or None, simdi(), v))
        if "kilit" in body or "plan_tarih" in body or "plan_saat" in body:
            kilit = bool(body.get("kilit", True))
            c.execute("UPDATE videolar SET plan_kilit=? WHERE id=?", (int(kilit), v))
    return {"ok": True}


@app.post("/api/{k}/video/{v}/ozgunluk")
def api_ozgunluk(k: str, v: str, body: dict):
    with db(k) as c:
        r = video_al(c, v)
        oz = {key: bool(body.get(key)) for key in OZGUNLUK}
        c.execute("UPDATE videolar SET ozgunluk=?, guncelleme=? WHERE id=?", (json.dumps(oz), simdi(), v))
        if r["durum"] == "yuklemeye_hazir" and not all(oz.values()):
            c.execute("UPDATE videolar SET durum='uretildi' WHERE id=?", (v,))
            return {"ok": True, "uyari": "Liste eksik kaldı; durum 'Üretildi'ye döndü."}
    return {"ok": True}


@app.post("/api/{k}/video/{v}/durum")
def api_durum(k: str, v: str, body: dict):
    yeni = body.get("durum")
    if yeni not in DURUMLAR:
        raise HTTPException(400, "Geçersiz durum")
    with db(k) as c:
        r = video_al(c, v)
        if yeni == "yuklemeye_hazir":
            oz = json.loads(r["ozgunluk"] or "{}")
            eksik = [t for key, t in OZGUNLUK.items() if not oz.get(key)]
            if eksik:
                raise HTTPException(400, "Önce özgünlük listesini tamamla: " + "; ".join(eksik))
            if not mp4ler(k, v):
                raise HTTPException(400, "Klasörde mp4 yok")
        c.execute("UPDATE videolar SET durum=?, guncelleme=? WHERE id=?", (yeni, simdi(), v))
    return {"ok": True}


@app.post("/api/{k}/video/{v}/puan")
def api_puan(k: str, v: str, body: dict):
    y = int(body.get("yildiz") or 0)
    if not 1 <= y <= 5:
        raise HTTPException(400, "Yıldız 1-5 olmalı")
    etik = [e for e in body.get("etiketler", []) if e in ETIKETLER]
    with db(k) as c:
        video_al(c, v)
        c.execute("INSERT INTO puanlar(video,dosya,yildiz,etiketler,notlar,tarih) VALUES(?,?,?,?,?,?)",
                  (v, body.get("dosya"), y, ",".join(etik), body.get("notlar", ""), simdi()))
    return {"ok": True}


@app.get("/api/{k}/medya/{v}/{dosya}")
def api_medya(k: str, v: str, dosya: str):
    p = icinde(kdir(k) / "videolar", kdir(k) / "videolar" / v / dosya)
    if not p.is_file() or p.suffix.lower() != ".mp4":
        raise HTTPException(404)
    return FileResponse(p, media_type="video/mp4")


@app.post("/api/{k}/klasor-ac")
def api_klasor_ac(k: str, body: dict):
    """Windows Gezgini'nde aç (sadece kanal klasörü içinde)."""
    hedef = icinde(kdir(k), kdir(k) / body.get("yol", ""))
    if not hedef.exists():
        raise HTTPException(404, "Yol yok")
    if sys.platform == "win32":
        subprocess.Popen(["explorer", f"/select,{hedef}"] if hedef.is_file() else ["explorer", str(hedef)])
    else:
        subprocess.Popen(["xdg-open" if sys.platform.startswith("linux") else "open",
                          str(hedef.parent if hedef.is_file() else hedef)])
    return {"ok": True}


@app.post("/api/{k}/video/{v}/yuklendi")
def api_yuklendi(k: str, v: str, body: dict):
    url = (body.get("url") or "").strip()
    m = re.search(r"(?:v=|youtu\.be/|shorts/|video/)([\w-]{11})", url)
    if not m:
        raise HTTPException(400, "Geçerli bir YouTube linki değil")
    with db(k) as c:
        r = video_al(c, v)
        bugun = dt.date.today().isoformat()
        tarih = body.get("tarih") or r["plan_tarih"] or bugun  # Studio'da planlıysa yayın tarihi o gün
        c.execute("UPDATE videolar SET durum='yuklendi', video_id=?, url=?, yayin_tarihi=?, plan_tarih=?, guncelleme=? WHERE id=?",
                  (m.group(1), url, tarih, tarih, simdi(), v))
        senkron(k, c)  # gün+saat geçtiyse "yayınlandı"ya geçer
    return {"ok": True, "video_id": m.group(1)}


@app.post("/api/{k}/youtube/esitle")
def api_youtube_esitle(k: str):
    """Resmi API'den (salt okuma) yüklenmiş videoların gerçek durumunu al: gizli/planlı/herkese açık, planlanan saat."""
    hz = youtube_api.durum(k)
    if not hz["hazir"]:
        raise HTTPException(400, hz["neden"])
    with db(k) as c:
        vids = {r["video_id"]: r["id"] for r in c.execute("SELECT id, video_id FROM videolar WHERE video_id IS NOT NULL")}
        if not vids:
            return {"ok": True, "videolar": []}
        try:
            bilgi = youtube_api.durumlar(list(vids), k)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, f"YouTube API: {e}")
        out = []
        for yid, b in bilgi.items():
            v = vids[yid]
            if b.get("yayin"):  # planlı ya da yayınlanmış: gün + saat YouTube'dakiyle aynı olsun
                c.execute("UPDATE videolar SET plan_tarih=?, plan_saat=?, plan_kilit=1, guncelleme=? WHERE id=?",
                          (b["yayin"][:10], b["yayin"][11:16], simdi(), v))
            if b.get("baslik"):  # başlık Studio'da değiştiyse panel de aynısını göstersin
                c.execute("UPDATE videolar SET baslik=? WHERE id=?", (b["baslik"], v))
            if b["gorunurluk"] == "public":
                c.execute("UPDATE videolar SET durum='yayinlandi' WHERE id=?", (v,))
            out.append({"video": v, **b})
        senkron(k, c)
    return {"ok": True, "videolar": out}


@app.post("/api/{k}/video/{v}/api-yukle")
def api_yukle(k: str, v: str, body: dict):
    """Resmi YouTube Data API ile TEK video, gizli olarak. Onay olmadan çalışmaz."""
    if body.get("onay") is not True:
        raise HTTPException(400, "Onay gerekli")
    st = youtube_api.durum(k)
    if not st["hazir"]:
        raise HTTPException(400, st["neden"])
    with db(k) as c:
        r = video_al(c, v)
    if r["durum"] != "yuklemeye_hazir":
        raise HTTPException(400, "Video 'Yüklemeye hazır' durumunda değil")
    dosya = body.get("dosya") or (mp4ler(k, v) or [None])[0]
    if not dosya or dosya not in mp4ler(k, v):
        raise HTTPException(400, "mp4 bulunamadı")
    if not _yukleme_kilidi.acquire(blocking=False):
        raise HTTPException(409, "Başka bir yükleme sürüyor")
    try:
        vid = youtube_api.yukle(kdir(k) / "videolar" / v / dosya, r["baslik"] or v, r["aciklama"] or "",
                                [t.strip() for t in (r["etiketler"] or "").split(",") if t.strip()], kanal=k)
    finally:
        _yukleme_kilidi.release()
    with db(k) as c:
        c.execute("UPDATE videolar SET durum='yuklendi', video_id=?, guncelleme=? WHERE id=?", (vid, simdi(), v))
    return {"ok": True, "video_id": vid, "studio": f"https://studio.youtube.com/video/{vid}/edit"}


# ---------------------------------------------------------------- referanslar + görevler
VIDEO_UZANTI = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


@app.get("/api/{k}/referanslar")
def api_referanslar(k: str):
    rd = kdir(k) / "referans"
    out = []
    for p in sorted(rd.iterdir()):
        if p.suffix.lower() in VIDEO_UZANTI:
            oz = rd / (p.stem + ".stil_ozeti.json")
            out.append({"dosya": p.name, "boyut_mb": round(p.stat().st_size / 1e6, 1),
                        "ozet": json.loads(oku(oz)) if oz.exists() else None})
    return out


@app.post("/api/{k}/referans/{dosya}/analiz")
def api_referans_analiz(k: str, dosya: str):
    rd = kdir(k) / "referans"
    p = icinde(rd, rd / dosya)
    if not p.is_file():
        raise HTTPException(404)
    ozet = analiz.analiz_et(p)
    (rd / (p.stem + ".stil_ozeti.json")).write_text(json.dumps(ozet, ensure_ascii=False, indent=1),
                                                     encoding="utf-8")
    return ozet


@app.get("/api/{k}/isler")
def api_isler(k: str):
    out = []
    for p in sorted((kdir(k) / "isler").glob("*.json"), reverse=True):
        try:
            out.append({"dosya": p.name, **json.loads(oku(p))})
        except json.JSONDecodeError:
            out.append({"dosya": p.name, "hata": "okunamadı"})
    return out


@app.post("/api/{k}/is")
def api_is_ekle(k: str, body: dict):
    konu = (body.get("konu") or "").strip()
    if not konu:
        raise HTTPException(400, "Konu boş")
    ref = body.get("referans") or None
    rd = kdir(k) / "referans"
    ozet = None
    if ref:
        icinde(rd, rd / ref)
        oz = rd / (Path(ref).stem + ".stil_ozeti.json")
        ozet = json.loads(oku(oz)) if oz.exists() else None
    slug = re.sub(r"[^a-z0-9]+", "-", konu.lower().translate(str.maketrans("çğıöşüâî", "cgiosuai")))[:40].strip("-")
    ad = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + (slug or "video") + ".json"
    gorev = {"tur": "yeni_video", "kanal": k, "konu": konu, "referans": ref, "stil_ozeti": ozet,
             "notlar": body.get("notlar", ""), "durum": "bekliyor", "olusturma": simdi(),
             "talimat": "Terminalde Claude: /nob-fikir → /nob-senaryo akışıyla işle. Referanstan SADECE "
                        "yapı bilgisini (süre, tempo, kesme sıklığı) kullan; içeriğini, sesini, görüntüsünü kopyalama."}
    (kdir(k) / "isler" / ad).write_text(json.dumps(gorev, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "dosya": ad}


# ---------------------------------------------------------------- kanca testi
@app.get("/api/{k}/kanca")
def api_kanca(k: str):
    with db(k) as c:
        senkron(k, c)
        testler = [dict(r, secenekler=json.loads(r["secenekler"]))
                   for r in c.execute("SELECT * FROM kanca_testleri ORDER BY id DESC")]
        vids = [dict(id=r["id"], baslik=r["baslik"]) for r in c.execute("SELECT id, baslik FROM videolar WHERE durum!='arsiv' ORDER BY id")]
    return {"testler": testler, "videolar": vids}


@app.get("/api/{k}/video/{v}/kanca-adaylari")
def api_kanca_adaylari(k: str, v: str):
    kj = json_oku(icinde(kdir(k) / "videolar", kdir(k) / "videolar" / v / "kancalar.json"))
    if kj and kj.get("adaylar"):
        return [a["metin"] if isinstance(a, dict) else str(a) for a in kj["adaylar"]][:3]
    t = oku(icinde(kdir(k) / "videolar", kdir(k) / "videolar" / v / "senaryo.md"))
    blok = re.search(r"## Kanca adaylar[ıi].*?\n(.*?)(\n## |\Z)", t, re.S)
    out = []
    if blok:
        for line in blok.group(1).splitlines():
            m = re.match(r"^\|\s*(.+?)\s*\|", line)
            if m and not re.match(r"^[-:\s]+$", m.group(1)) and m.group(1).lower() not in ("aday",):
                out.append(re.sub(r"\*\*|\(mevcut\)", "", m.group(1)).strip())
    return out[:3]


@app.post("/api/{k}/kanca")
def api_kanca_kaydet(k: str, body: dict):
    sec = [s.strip() for s in body.get("secenekler", []) if s and s.strip()]
    if not 2 <= len(sec) <= 3:
        raise HTTPException(400, "2 ya da 3 seçenek gerekli")
    i = body.get("secilen")
    if not isinstance(i, int) or not 0 <= i < len(sec):
        raise HTTPException(400, "Bir seçenek seç")
    with db(k) as c:
        c.execute("INSERT INTO kanca_testleri(video,konu,secenekler,secilen,neden,tarih) VALUES(?,?,?,?,?,?)",
                  (body.get("video"), body.get("konu", ""), json.dumps(sec, ensure_ascii=False), i,
                   body.get("neden", ""), simdi()))
    return {"ok": True}


# ---------------------------------------------------------------- takvim
@app.get("/api/{k}/takvim")
def api_takvim(k: str):
    with db(k) as c:
        senkron(k, c)
        vids = [dict(r) for r in c.execute(
            "SELECT id, baslik, durum, plan_tarih, plan_saat, plan_kilit FROM videolar WHERE durum!='arsiv' ORDER BY plan_tarih IS NULL, plan_tarih, id")]
        ay = ayarlar_oku(c)
        el = [dict(r) for r in c.execute("SELECT * FROM takvim_el ORDER BY tarih, saat")]
    return {"videolar": vids, "fikirler": havuz_oku(k), "ayarlar": ay, "el_eklenen": el,
            "claude_plan": json_oku(kdir(k) / "kanal" / "yayin_plani.json")}


VARSAYILAN_AYAR = {"yayin_gunleri": [0, 2, 4], "yayin_saati": "19:00", "oto_plan": True, "plan_iptal": []}


def ayarlar_oku(c):
    ay = dict(VARSAYILAN_AYAR)
    for r in c.execute("SELECT anahtar, deger FROM ayarlar"):
        ay[r["anahtar"]] = json.loads(r["deger"])
    return ay


@app.post("/api/{k}/ayarlar")
def api_ayarlar(k: str, body: dict):
    with db(k) as c:
        if "yayin_gunleri" in body:
            g = sorted({int(x) for x in body["yayin_gunleri"] if 0 <= int(x) <= 6})
            if not g:
                raise HTTPException(400, "En az bir yayın günü seç")
            c.execute("REPLACE INTO ayarlar VALUES('yayin_gunleri', ?)", (json.dumps(g),))
        if "yayin_saati" in body:
            if not re.fullmatch(r"\d{2}:\d{2}", body["yayin_saati"] or ""):
                raise HTTPException(400, "Saat SS:DD olmalı")
            c.execute("REPLACE INTO ayarlar VALUES('yayin_saati', ?)", (json.dumps(body["yayin_saati"]),))
        if "oto_plan" in body:
            c.execute("REPLACE INTO ayarlar VALUES('oto_plan', ?)", (json.dumps(bool(body["oto_plan"])),))
    return {"ok": True}


@app.post("/api/{k}/takvim/ekle")
def api_takvim_ekle(k: str, body: dict):
    """Henüz videosu olmayan bir fikri / notu takvime elle koy."""
    tarih, saat, ad = body.get("tarih") or "", body.get("saat") or "", (body.get("baslik") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih) or not re.fullmatch(r"(\d{2}:\d{2})?", saat) or not ad:
        raise HTTPException(400, "Tarih ve başlık gerekli")
    with db(k) as c:
        c.execute("INSERT INTO takvim_el(tarih, saat, baslik, eklendi) VALUES(?,?,?,?)", (tarih, saat or None, ad[:200], simdi()))
    return {"ok": True}


@app.post("/api/{k}/takvim/el/{i}/kaldir")
def api_takvim_el_kaldir(k: str, i: int):
    with db(k) as c:
        c.execute("DELETE FROM takvim_el WHERE id=?", (i,))
    return {"ok": True}


@app.post("/api/{k}/takvim/iptal")
def api_takvim_iptal(k: str, body: dict):
    """Claude planındaki (videosu olmayan) bir öneriyi takvimden gizle / geri getir. Plan ajanı bunu görür."""
    anahtar = (body.get("anahtar") or "").strip()[:300]
    if not anahtar:
        raise HTTPException(400, "anahtar gerekli")
    with db(k) as c:
        iptal = [x for x in ayarlar_oku(c)["plan_iptal"] if x != anahtar]
        if body.get("iptal", True):
            iptal.append(anahtar)
        c.execute("REPLACE INTO ayarlar VALUES('plan_iptal', ?)", (json.dumps(iptal[-200:], ensure_ascii=False),))
    return {"ok": True}


@app.post("/api/{k}/takvim/dagit")
def api_dagit(k: str):
    """Tarihi olmayan (yayınlanmamış) videoları sıradaki boş yayın günlerine yerleştir."""
    with db(k) as c:
        senkron(k, c)
        ay = ayarlar_oku(c)
        dolu = {r["plan_tarih"] for r in c.execute("SELECT plan_tarih FROM videolar WHERE plan_tarih IS NOT NULL")}
        bekleyen = [r["id"] for r in c.execute(
            "SELECT id FROM videolar WHERE plan_tarih IS NULL AND durum NOT IN ('yayinlandi','fikir') ORDER BY id")]
        gun, atanan = dt.date.today() + dt.timedelta(days=1), []
        for v in bekleyen:
            while gun.weekday() not in ay["yayin_gunleri"] or gun.isoformat() in dolu:
                gun += dt.timedelta(days=1)
            c.execute("UPDATE videolar SET plan_tarih=?, plan_saat=?, guncelleme=? WHERE id=?",
                      (gun.isoformat(), ay["yayin_saati"], simdi(), v))
            dolu.add(gun.isoformat())
            atanan.append({"video": v, "tarih": gun.isoformat()})
    return {"ok": True, "atanan": atanan}


def plan_uygula(k, secilen=None, ayar=True):
    """yayin_plani.json'u takvime işle: var olan, yayınlanmamış videoların tarihleri (+ isteğe bağlı yayın düzeni)."""
    plan = json_oku(kdir(k) / "kanal" / "yayin_plani.json") or {}
    n, ayar_degisti = 0, False
    with db(k) as c:
        senkron(k, c)
        for o in plan.get("oneriler", []):
            v = o.get("video")
            if not v or (secilen is not None and v not in secilen):
                continue
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", o.get("tarih") or "") and \
               re.fullmatch(r"(\d{2}:\d{2})?", o.get("saat") or ""):
                n += c.execute("UPDATE videolar SET plan_tarih=?, plan_saat=?, guncelleme=? "
                               "WHERE id=? AND durum!='yayinlandi' AND COALESCE(plan_kilit,0)=0",
                               (o["tarih"], o.get("saat") or None, simdi(), v)).rowcount
        ao = plan.get("ayar_onerisi")
        if ayar and isinstance(ao, dict):
            g = sorted({int(x) for x in ao.get("yayin_gunleri") or [] if str(x).isdigit() and 0 <= int(x) <= 6})
            if g:
                c.execute("REPLACE INTO ayarlar VALUES('yayin_gunleri', ?)", (json.dumps(g),))
                ayar_degisti = True
            if re.fullmatch(r"\d{2}:\d{2}", ao.get("yayin_saati") or ""):
                c.execute("REPLACE INTO ayarlar VALUES('yayin_saati', ?)", (json.dumps(ao["yayin_saati"]),))
                ayar_degisti = True
        c.execute("REPLACE INTO ayarlar VALUES('plan_uygulandi', ?)",
                  (json.dumps({"plan": plan.get("olusturma"), "zaman": simdi(), "video": n, "ayar": ayar_degisti}),))
    return {"uygulanan": n, "ayar_degisti": ayar_degisti}


@app.post("/api/{k}/takvim/claude-uygula")
def api_plan_uygula(k: str, body: dict):
    """Claude'un yayin_plani.json önerilerinden seçilenleri (ve istenirse yayın düzeni önerisini) uygula."""
    r = plan_uygula(k, set(body.get("videolar") or []), ayar=bool(body.get("ayar")))
    return {"ok": True, **r}


# ---------------------------------------------------------------- performans
CSV_ALAN = {
    "goruntulenme": ["görüntüleme", "views"],
    "ort_izlenme_yuzde": ["ortalama görüntüleme yüzdesi", "average percentage viewed"],
    "ort_izlenme_sn": ["ortalama görüntüleme süresi", "average view duration"],
    "izleyen_yuzde": ["izlemeyi seç", "stayed to watch", "viewed vs"],
    "begeni": ["beğeni", "likes"],
    "yorum": ["yorum", "comments"],
    "abone": ["kazanılan abone", "abone", "subscribers"],
}


def sutun_bul(basliklar, anahtarlar, tam=False):
    low = [h.strip().lower() for h in basliklar]
    for a in anahtarlar:
        for i, h in enumerate(low):
            if (h == a) if tam else (h.startswith(a) or a in h):
                return i
    return None


@app.get("/api/{k}/performans")
def api_performans(k: str):
    with db(k) as c:
        senkron(k, c)
        vids = [dict(r) for r in c.execute(
            "SELECT * FROM videolar WHERE durum='yayinlandi' ORDER BY yayin_tarihi DESC")]
        for v in vids:
            v["olcumler"] = [dict(r) for r in c.execute(
                "SELECT * FROM performans WHERE video=? ORDER BY tarih, id", (v["id"],))]
            v["tutma"] = [dict(r, noktalar=json.loads(r["noktalar"])) for r in c.execute(
                "SELECT * FROM tutma WHERE video=? ORDER BY id DESC LIMIT 1", (v["id"],))]
    return vids


PERF_ALAN = ("goruntulenme", "ort_izlenme_yuzde", "ort_izlenme_sn", "izleyen_yuzde", "begeni", "yorum", "abone")


@app.post("/api/{k}/performans")
def api_perf_ekle(k: str, body: dict):
    v = body.get("video")
    with db(k) as c:
        video_al(c, v)
        vals = [sayi(body.get(a)) for a in PERF_ALAN]
        if all(x is None for x in vals):
            raise HTTPException(400, "En az bir rakam gir")
        c.execute(f"INSERT INTO performans(video,tarih,kaynak,{','.join(PERF_ALAN)},notlar) VALUES(?,?,?,{','.join('?' * len(PERF_ALAN))},?)",
                  (v, body.get("tarih") or dt.date.today().isoformat(), "elle", *vals, body.get("notlar", "")))
    threading.Thread(target=oto_kontrol, args=(k,), daemon=True).start()
    return {"ok": True}


@app.post("/api/{k}/performans/csv")
async def api_perf_csv(k: str, video: str = Form(...), tur: str = Form(...), dosya: UploadFile = File(...)):
    raw = await dosya.read()
    rows = [r for r in csv_satirlari(raw) if any(x.strip() for x in r)]
    if len(rows) < 2:
        raise HTTPException(400, "CSV boş görünüyor")
    bugun = dt.date.today().isoformat()
    kd = kdir(k)
    kayit = kd / "analiz" / "veriler" / f"{video}-{tur}-{bugun}.csv"
    icinde(kd / "analiz" / "veriler", kayit)
    if not kayit.exists():  # aynı gün ikinci yükleme eskisinin üstüne yazmaz
        kayit.write_bytes(raw)
    with db(k) as c:
        r = video_al(c, video)
        if tur == "tutma":
            pts = []
            for row in rows:
                if len(row) >= 2 and sayi(row[0]) is not None and sayi(row[1]) is not None:
                    pts.append([sayi(row[0]), sayi(row[1])])
            if len(pts) < 3:
                raise HTTPException(400, "Tutma CSV'sinde konum/yüzde sütunları bulunamadı")
            c.execute("INSERT INTO tutma(video,tarih,dosya,noktalar) VALUES(?,?,?,?)",
                      (video, bugun, kayit.name, json.dumps(pts)))
            return {"ok": True, "nokta": len(pts)}
        head = rows[0]
        idx = {a: sutun_bul(head, keys, tam=(a == "goruntulenme")) for a, keys in CSV_ALAN.items()}
        i_id = sutun_bul(head, ["içerik", "content", "video"], tam=True)
        i_ad = sutun_bul(head, ["video başlığı", "video title"])
        hedef = None
        for row in rows[1:]:
            if row and row[0].strip().lower() in ("toplam", "total"):
                continue
            if (i_id is not None and r["video_id"] and row[i_id].strip() == r["video_id"]) or \
               (i_ad is not None and r["baslik"] and row[i_ad].strip() == r["baslik"]):
                hedef = row
                break
            hedef = hedef or row
        if hedef is None or all(i is None for i in idx.values()):
            raise HTTPException(400, "Tanınan sütun yok (Görüntüleme, Ortalama görüntüleme yüzdesi...)")
        vals = [sayi(hedef[idx[a]]) if idx[a] is not None and idx[a] < len(hedef) else None for a in PERF_ALAN]
        c.execute(f"INSERT INTO performans(video,tarih,kaynak,{','.join(PERF_ALAN)},notlar) VALUES(?,?,?,{','.join('?' * len(PERF_ALAN))},?)",
                  (video, bugun, "csv:" + kayit.name, *vals, ""))
    threading.Thread(target=oto_kontrol, args=(k,), daemon=True).start()
    return {"ok": True, "alanlar": {a: idx[a] is not None for a in PERF_ALAN}}


# ---------------------------------------------------------------- özet → ogrenilenler.md
BAS, SON = "<!-- panel-ozet:baslangic -->", "<!-- panel-ozet:bitis -->"


@app.post("/api/{k}/ozet")
def api_ozet(k: str):
    with db(k) as c:
        senkron(k, c)
        vids = [dict(r) for r in c.execute("SELECT * FROM videolar WHERE durum!='arsiv' ORDER BY id")]
        satir = []
        for v in vids:
            p = c.execute("SELECT AVG(yildiz) a, COUNT(*) n, GROUP_CONCAT(etiketler) e FROM puanlar WHERE video=?",
                          (v["id"],)).fetchone()
            sp = son_perf(c, v["id"])
            if not p["n"] and not sp:
                continue
            etik = [e for e in (p["e"] or "").split(",") if e]
            sik = ", ".join(f"{e}×{etik.count(e)}" for e in sorted(set(etik), key=lambda x: -etik.count(x)))
            perf = (f"{sp['goruntulenme'] or '—'} görüntüleme · ort. izlenme %{sp['ort_izlenme_yuzde'] or '—'}"
                    f" · izlemeyi seçen %{sp['izleyen_yuzde'] or '—'} ({sp['tarih']})") if sp else "veri yok"
            satir.append(f"| {v['id']} | {v['durum']} | {round(p['a'], 1) if p['a'] else '—'} ({p['n']}) | {sik or '—'} | {perf} |")
        kt = [dict(r) for r in c.execute("SELECT * FROM kanca_testleri ORDER BY id DESC LIMIT 10")]
    kanca = [f"- {t['tarih'][:10]} · {t['video'] or t['konu']}: seçilen \"{json.loads(t['secenekler'])[t['secilen']]}\""
             f" — neden: {t['neden'] or '—'}" for t in kt]
    blok = "\n".join([
        BAS, f"## Panel özeti (otomatik · {simdi()[:16].replace('T', ' ')})",
        "_Ham veri; ders değil. Derse çevirmek /nob-analiz'in işi. Az veriyle sonuç çıkarma._", "",
        "| Video | Durum | Puan ort. (adet) | Etiket sıklığı | Son performans |", "|---|---|---|---|---|",
        *(satir or ["| — | — | — | — | henüz veri yok |"]), "",
        "**Kanca testi seçimleri:**", *(kanca or ["- henüz yok"]), SON])
    p = kdir(k) / "kanal" / "ogrenilenler.md"
    t = oku(p)
    if BAS in t and SON in t:
        t = t[:t.index(BAS)] + blok + t[t.index(SON) + len(SON):]
    else:
        t = t.rstrip() + "\n\n" + blok + "\n"
    p.write_text(t, encoding="utf-8")
    return {"ok": True, "video_sayisi": len(satir)}


# ---------------------------------------------------------------- Claude ajanları
def json_oku(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except (json.JSONDecodeError, OSError):
        return None


def baglam(k, tur, v):
    with db(k) as c:
        senkron(k, c)
        if tur == "videolar":
            vids = [{a: r[a] for a in ("id", "baslik", "durum", "plan_tarih", "plan_saat", "yayin_tarihi")}
                    for r in c.execute("SELECT * FROM videolar WHERE durum!='arsiv' ORDER BY id")]
            ay = ayarlar_oku(c)
            todo = [r["metin"] for r in c.execute("SELECT metin FROM yapilacaklar WHERE yapildi=0")]
            return json.dumps({"videolar": vids, "yayin_duzeni": ay, "acik_yapilacaklar": todo,
                               "gun_numaralari": "0=Pazartesi ... 6=Pazar"}, ensure_ascii=False, indent=1)
        if tur == "plan":
            vids = []
            for r in c.execute("SELECT * FROM videolar WHERE durum!='arsiv' ORDER BY id"):
                d = {a: r[a] for a in ("id", "baslik", "durum", "plan_tarih", "plan_saat", "yayin_tarihi")}
                d["olcumler"] = [{a: x[a] for a in ("tarih", "goruntulenme", "ort_izlenme_yuzde", "ort_izlenme_sn",
                                                    "izleyen_yuzde", "begeni", "yorum", "abone")}
                                 for x in c.execute("SELECT * FROM performans WHERE video=? ORDER BY tarih", (r["id"],))]
                for o in d["olcumler"]:
                    if o["izleyen_yuzde"] is not None:
                        o["kaydirma_orani"] = round(100 - o["izleyen_yuzde"], 1)
                p = c.execute("SELECT AVG(yildiz) a, COUNT(*) n FROM puanlar WHERE video=?", (r["id"],)).fetchone()
                d["kendi_puanim"] = round(p["a"], 1) if p["a"] else None
                vids.append(d)
            kt = [{"video": x["video"], "secenekler": json.loads(x["secenekler"]), "secilen": x["secilen"], "neden": x["neden"]}
                  for x in c.execute("SELECT * FROM kanca_testleri ORDER BY id DESC LIMIT 10")]
            ay = {a: b for a, b in ayarlar_oku(c).items() if a in ("yayin_gunleri", "yayin_saati")}
            onceki = json_oku(kdir(k) / "kanal" / "yayin_plani.json")
            kul = {"elle_tarih_verilen_videolar": [{"id": x["id"], "plan_tarih": x["plan_tarih"]}
                                                    for x in c.execute("SELECT * FROM videolar WHERE plan_kilit=1 AND durum!='arsiv'")],
                   "elle_eklenen": [{"tarih": x["tarih"], "baslik": x["baslik"]} for x in c.execute("SELECT * FROM takvim_el")],
                   "iptal_edilen_oneriler": ayarlar_oku(c)["plan_iptal"]}
            return json.dumps({"videolar": vids, "kanca_testleri": kt, "yayin_duzeni": ay, "kullanici_takvimi": kul,
                               "onceki_plan": {a: (onceki or {}).get(a) for a in ("olusturma", "durum_ozeti", "taktik")},
                               "bugun": dt.date.today().isoformat(), "gun_numaralari": "0=Pazartesi ... 6=Pazar"},
                              ensure_ascii=False, indent=1)
        if tur == "performans" and v:
            r = video_al(c, v)
            perf = [dict(x) for x in c.execute("SELECT * FROM performans WHERE video=? ORDER BY tarih", (v,))]
            tut = [dict(x) for x in c.execute("SELECT tarih, dosya FROM tutma WHERE video=?", (v,))]
            pu = [dict(x) for x in c.execute("SELECT yildiz, etiketler, notlar FROM puanlar WHERE video=?", (v,))]
            return json.dumps({"video": {a: r[a] for a in ("id", "baslik", "video_id", "url", "yayin_tarihi")},
                               "olcumler": perf, "tutma_csvleri": tut, "kendi_puanlarim": pu}, ensure_ascii=False, indent=1)
    return ""


@app.get("/api/ajanlar")
def api_ajanlar():
    return ajanlar.liste()


@app.post("/api/{k}/ajan/{aid}")
def api_ajan_baslat(k: str, aid: str, body: dict):
    kdir(k)
    v = body.get("video") or None
    if v:
        with db(k) as c:
            senkron(k, c)
            video_al(c, v)
    d = ajanlar.AJANLAR.get(aid)
    if not d:
        raise HTTPException(404, "Bilinmeyen ajan")
    try:
        return ajan_baslat(k, aid, v, body.get("girdi", ""))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))


def ajan_baslat(k, aid, v=None, girdi="", kaynak="kullanici"):
    d = ajanlar.AJANLAR[aid]
    bitince = None
    if aid == "plan":
        with db(k) as c:
            oto = ayarlar_oku(c).get("oto_plan", True)
        if oto:  # otomatik modda plan bitince takvime ve yayın düzenine kendiliğinden işlenir
            bitince = lambda j: plan_uygula(k)  # noqa: E731
    return ajanlar.baslat(k, aid, v, girdi, baglam(k, d.get("baglam"), v) if d.get("baglam") else "",
                          bitince=bitince, kaynak=kaynak)


# ---------------------------------------------------------------- otomatik döngü: veri → analiz → plan
_oto_kilit = threading.Lock()


def oto_kontrol(k):
    """Otomatik plan açıksa: yeni performans verisi olan videoları analiz ettir, sonra planı yenile.
    Plan en fazla günde bir, veri yoksa haftada bir yenilenir. Hiçbir şey yayınlanmaz."""
    if not ajanlar.claude_bin() or not _oto_kilit.acquire(blocking=False):
        return
    try:
        with db(k) as c:
            senkron(k, c)
            ay = ayarlar_oku(c)
            if not ay.get("oto_plan", True):
                return
            son_veri = {r["video"]: r["t"] for r in c.execute(
                "SELECT video, MAX(id) t FROM performans GROUP BY video")}
            veri_isaret = ay.get("oto_veri_isaret", {})
            yeni = [v for v, t in son_veri.items() if veri_isaret.get(v) != t]
            c.execute("REPLACE INTO ayarlar VALUES('oto_veri_isaret', ?)", (json.dumps(son_veri),))
            son_plan = ay.get("oto_son_plan")
        for v in yeni:
            ajan_baslat(k, "analiz", v, "Otomatik: yeni performans verisi girildi.", kaynak="otomatik")
        bugun = dt.date.today()
        sp = dt.date.fromisoformat(son_plan) if son_plan else None
        if (yeni and sp != bugun) or not sp or (bugun - sp).days >= 7:
            ajan_baslat(k, "plan", None, "Otomatik tur: " + ("yeni performans verisi" if yeni else "haftalık yenileme"),
                        kaynak="otomatik")
            with db(k) as c:
                c.execute("REPLACE INTO ayarlar VALUES('oto_son_plan', ?)", (json.dumps(bugun.isoformat()),))
    except Exception as e:  # noqa: BLE001
        print("oto_kontrol hata:", e)
    finally:
        _oto_kilit.release()


def oto_dongu():
    import time
    time.sleep(20)
    while True:
        for kn in kanallar():
            oto_kontrol(kn["id"])
        time.sleep(3600)


@app.on_event("startup")
def _oto_baslat():
    threading.Thread(target=oto_dongu, daemon=True).start()


@app.get("/api/{k}/ajan-isler")
def api_ajan_isler(k: str, video: str = None, ajan: str = None):
    kdir(k)
    return ajanlar.isler(k, video, ajan)


@app.get("/api/{k}/dosya")
def api_dosya(k: str, yol: str):
    """Ajanın ürettiği metin dosyasını oku (sadece kanal klasörü içinde, .md/.json/.txt)."""
    p = icinde(kdir(k), kdir(k) / yol)
    if not p.is_file() or p.suffix.lower() not in (".md", ".json", ".txt"):
        raise HTTPException(404)
    return {"yol": yol, "icerik": oku(p)}


@app.get("/api/youtube/durum")
def api_youtube_durum():
    return youtube_api.durum()


app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    print(f"Panel: http://{HOST}:{PORT}  (kapatmak için Ctrl+C)")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
