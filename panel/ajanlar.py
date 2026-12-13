"""Panelden Claude ajanlarını (skill'leri) başsız çalıştırma.

- Yerel `claude` komutunu (Claude Code) `-p` ile çağırır; proje klasöründe, sınırlı araçlarla.
- Aynı anda TEK ajan çalışır. Her çalışma Kanallar/<Kanal>/isler/ajan/<id>.json olarak kaydedilir.
- Ajanlar hiçbir şeyi yüklemez/yayınlamaz, tarayıcı kullanmaz, dosya silmez; sonuçlar dosyaya yazılır,
  panel bunları "öneri" olarak gösterir — uygulamak kullanıcının tıklamasıyla olur.
"""
import datetime as dt, json, os, shutil, subprocess, sys, threading, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KANALLAR = ROOT / "Kanallar"
ZAMAN_ASIMI = 30 * 60

IZINLI = ["Read", "Write", "Edit", "Glob", "Grep", "Skill", "WebSearch", "WebFetch",
          "Bash(python:*)", "Bash(python3:*)", "Bash(ls:*)", "Bash(wc:*)"]
YASAK = ["mcp__claude-in-chrome", "Bash(rm:*)", "Bash(del:*)", "Bash(curl:*)", "Bash(git:*)"]

PAKET_SEMA = """{
  "baslik": "seçilen başlık, en fazla 60 karakter",
  "baslik_alternatifleri": ["2-3 alternatif başlık"],
  "kapak_yazisi": "en fazla 3 kelime, başlığı tekrar etmeyen",
  "aciklama": "YouTube açıklaması: ilk 2 satır insanların arayacağı kelimelerle ne öğreneceğini söyler; sonra 2-4 cümle; sonra 'Kaynaklar:' bölümü (kaynaklar.md'den, uydurma yok); en sonda 3-5 hashtag",
  "etiketler": ["en fazla 15 etiket, gerçekten aranan yazımlar"],
  "oynatma_listesi": "önerilen oynatma listesi adı",
  "hedef_sorgular": ["bu videonun kazanması gereken 3 arama sorgusu"],
  "notlar": "kısa not / varsayımlar"
}"""

KANCA_SEMA = """{
  "adaylar": [{"metin": "ilk cümle", "puan": 0, "formul": "kullanılan kalıp", "not": "kısa"}],
  "onerilen": 0
}"""

PLAN_SEMA = """{
  "olusturma": "YYYY-AA-GGTSS:DD",
  "durum_ozeti": "1-2 cümle: son videolar nasıl gitti (rakamlarla; veri yoksa 'veri yok')",
  "seri_durumu": [{"seri": "konsept.md'deki seri adı", "yayinlanan": 0, "medyan_goruntulenme": null, "bu_hafta_gun": 0, "neden": "ağırlık gerekçesi ya da 'veri yok, eşit pay'"}],
  "oneriler": [{"video": "var olan klasör adı (örn. 01-buzdolabi) ya da null", "fikir": "video henüz yoksa havuzdaki fikir (yoksa null)",
                "seri": "konsept.md'deki seri adı", "format": "short | uzun", "tarih": "YYYY-AA-GG", "saat": "SS:DD",
                "hazirlik": "hazır | senaryo var | sadece fikir", "neden": "kısa gerekçe"}],
  "taktik": [{"degisiklik": "ne değişiyor (kanca türü, saat, sıklık, konu tipi, seri, format...)", "neden": "hangi veriye/derse dayanıyor", "veri": "dayandığı rakam ya da 'veri yok'"}],
  "ayar_onerisi": {"yayin_gunleri": [0, 2, 4], "yayin_saati": "SS:DD", "neden": "kısa"},
  "not": "varsayımlar"
}
ayar_onerisi'ni sadece mevcut yayın düzenini değiştirmek için gerçek bir gerekçe varsa yaz, yoksa null yap.
Gün numaraları: 0=Pazartesi ... 6=Pazar."""

# video: None (gerekmez) | "gerekli" | "secmeli";  girdi: None | (etiket, zorunlu_mu)
AJANLAR = {
    "paket": {
        "ad": "Başlık, açıklama ve etiketler", "grup": "Yayın", "beceriler": ["yt-package", "yt-seo"],
        "aciklama": "Video için başlık alternatifleri, kapak yazısı, açıklama, etiketler ve oynatma listesi önerir.",
        "video": "gerekli", "girdi": ("Ek istek (isteğe bağlı)", False),
        "cikti": "videolar/{v}/paket.json", "json": ["baslik", "aciklama", "etiketler"],
        "gorev": "Videonun senaryo.md, kaynaklar.md ve paket.md dosyalarını oku. yt-package becerisiyle 10 başlık yaz, "
                 "`python .claude/skills/yt-package/title.py` ile kontrol et, en iyisini seç; yt-seo becerisiyle açıklama ve "
                 "etiketleri yaz (sorgu testini yap). Sonucu TAM OLARAK şu şemayla, geçerli JSON olarak {cikti_tam} dosyasına yaz:\n"
                 + PAKET_SEMA + "\noynatma_listesi alanına kanal/konsept.md 'Seriler' tablosundaki seri adlarından videoya uyanı "
                 "aynen yaz. Ayrıca videonun paket.md dosyasını da bu içerikle güncelle.",
    },
    "plan": {
        "ad": "Yayın planı", "grup": "Yayın", "beceriler": ["yt-plan"],
        "aciklama": "Hazır ve yapımdaki videolar için yayın günü/saati önerir. Takvim sayfasında tek tıkla uygulanır.",
        "video": None, "girdi": ("Kısıt / not (ör. haftada 3 video, akşam 19:00)", False),
        "cikti": "kanal/yayin_plani.json", "json": ["oneriler"],
        "gorev": "yt-plan becerisini bu kanala uyarlayarak önümüzdeki 3-4 haftanın yayın planını yap.\n"
                 "1) Önce aşağıdaki panel verisindeki performans rakamlarını, puanları, kanca testlerini, "
                 "kanal/ogrenilenler.md'yi ve analiz/raporlar/ altındaki son raporları oku. Neyin tuttuğunu, neyin tutmadığını "
                 "rakamla özetle (durum_ozeti).\n"
                 "2) Uyarla: tutmayan bir şey varsa (düşük görüntüleme, yüksek kaydırma oranı, düşük ortalama izlenme) bir sonraki "
                 "videolarda başka bir taktik dene — kanca türü (soru/iddia), yayın saati, sıklık, konu tipi, seri bağlantısı, format. "
                 "Tutan bir şey varsa onu çoğalt. Her değişikliği 'taktik' listesine gerekçesi ve dayandığı rakamla yaz. Az veriyle "
                 "(1-2 video, ilk 48 saat) kesin hüküm verme; bunu 'test' olarak çerçevele. Veri yoksa sağduyuyla başla ve bunu söyle.\n"
                 "3) Seriler: kanal/konsept.md'deki 'Seriler' bölümünü ve seri kurallarını uygula. Her öneriye seri yaz. Haftalık "
                 "programda serileri dönüşümlü dağıt; yayınlanmış videoların görüntülenmesine göre serileri ağırlıklandır "
                 "(seri_durumu). Yayın sıklığı ayarlardaki yayın günleri kadardır (her yayın gününe 1 video). Format: Shorts ağırlıklı, "
                 "ayda 1 uzun video (format: 'uzun'), konusu en iyi giden seriden. Her öneride 'hazirlik' alanını videonun gerçek "
                 "durumuna göre yaz; hazır olmayan videoları en geç günlere koy.\n"
                 "4) Seri bağlantılarına uy (havuz.md 'Bağlantı' sütunu; bir videonun sonunda 'sıradaki videoda...' sözü verilen video "
                 "hemen ardından gelmeli). Yayınlanmış videolara tarih verme. Henüz üretilmemiş videolar için video=null, fikir=... yaz.\n"
                 "5) Yayın günü/saati değişikliği gerekiyorsa ayar_onerisi'ne yaz.\n"
                 "6) Kullanıcının elle yaptığı takvim kararlarına (bağlamdaki kullanici_takvimi) uy: elle tarih verilen videolara ve "
                 "elle eklenen günlere dokunma, o günleri dolu say; iptal edilen önerileri ('tarih|fikir') tekrar önerme.\n"
                 "Sonucu şu şemayla geçerli JSON olarak {cikti_tam} dosyasına yaz:\n" + PLAN_SEMA,
        "baglam": "plan",
    },
    "kanca": {
        "ad": "Kanca adayları", "grup": "Üretim", "beceriler": ["yt-script"],
        "aciklama": "Videonun ilk cümlesi için 5 kanca yazar ve Türkçe kanca puanlayıcıyla puanlar.",
        "video": "gerekli", "girdi": ("Ek istek (isteğe bağlı)", False),
        "cikti": "videolar/{v}/kancalar.json", "json": ["adaylar"],
        "gorev": "Videonun senaryo.md dosyasını oku. Kanal formülüne uygun 5 kanca adayı yaz (ilk 2 saniye, 5-8 kelime), "
                 "`python .claude/skills/yt-script/hookscore.py --tr <dosya>` ile puanla (geçici dosyayı scratch yerine "
                 "videonun klasörüne kanca_adaylari.txt olarak yazabilirsin). Puana göre sırala. Şu şemayla {cikti_tam} "
                 "dosyasına yaz:\n" + KANCA_SEMA,
    },
    "fikir": {
        "ad": "Fikir öner", "grup": "Üretim", "beceriler": ["nob-fikir"],
        "aciklama": "Öğrenilenlere ve fikir havuzuna dayanarak gerekçeli 3 video fikri önerir.",
        "video": None, "girdi": ("Yön / tema (isteğe bağlı)", False),
        "cikti": "fikirler/oneriler-{zaman}.md",
        "gorev": "nob-fikir becerisini uygula ve 3 öneriyi {cikti_tam} dosyasına Markdown olarak yaz. Kullanıcı henüz seçmediği "
                 "için havuz.md'deki durumları DEĞİŞTİRME ve video klasörü AÇMA; yeni fikirleri sadece öneri dosyasına yaz.",
    },
    "senaryo": {
        "ad": "Senaryo yaz", "grup": "Üretim", "beceriler": ["nob-senaryo", "yt-script"],
        "aciklama": "Konu ya da görev için olguları doğrular, 8 cümlelik senaryo, kaynaklar ve paket hazırlar.",
        "video": "secmeli", "girdi": ("Konu ya da görev dosyası (video seçmediysen zorunlu)", False),
        "cikti": None,
        "gorev": "nob-senaryo becerisini uygula. Video seçildiyse onun klasöründe çalış; seçilmediyse girdideki konu/görev için "
                 "videolar/ altında sıradaki numarayla yeni klasör aç (NN-konu). Olguları web'de doğrula. senaryo.md, "
                 "kaynaklar.md, paket.md yaz; ayrıca paket.json'u şu şemayla yaz:\n" + PAKET_SEMA +
                 "\nGirdi isler/ altındaki bir görev dosyasıysa, o JSON'daki \"durum\" alanını \"senaryo yazıldı\" yap ve "
                 "\"video_klasoru\" alanını ekle. havuz.md'deki ilgili satırın durumunu güncelle.",
    },
    "analiz": {
        "ad": "Performans analizi", "grup": "Analiz", "beceriler": ["nob-analiz", "yt-retention"],
        "aciklama": "Yayınlanmış videonun panele girilen rakamlarını ve CSV'lerini okur, rapor yazar, dersleri öğrenilenlere ekler.",
        "video": "gerekli", "girdi": ("Ek bağlam (isteğe bağlı)", False),
        "cikti": "analiz/raporlar/{v}-{gun}.md",
        "gorev": "nob-analiz becerisini uygula ama Studio'ya/tarayıcıya GİRME: veri olarak aşağıdaki panel ölçümlerini ve "
                 "analiz/veriler/ klasöründeki bu videoya ait CSV'leri kullan (tutma CSV'si varsa "
                 "`python .claude/skills/yt-retention/retention.py` ile oku). Raporu {cikti_tam} dosyasına yaz. Az veriyle "
                 "kesin ders çıkarma; dersi sadece veri yeterliyse ogrenilenler.md'ye ekle.",
        "baglam": "performans",
    },
    "durum": {
        "ad": "Durumu güncelle (Claude notları)", "grup": "Genel", "beceriler": [],
        "aciklama": "Kanalın durumunu özetler: öncelikler, sıradaki adım, uyarılar. Ana sayfadaki 'Claude notları' kutusuna yazılır.",
        "video": None, "girdi": None,
        "cikti": "kanal/durum.md",
        "gorev": "Kanalın klasörünü (fikirler/havuz.md, videolar/, isler/, analiz/raporlar/) ve aşağıdaki panel verisini incele. "
                 "{cikti_tam} dosyasını baştan yaz (en fazla ~25 satır Markdown): '## Şu an', '## Sıradaki 3 adım' (somut, "
                 "kimin yapacağı belli), '## Dikkat' (eksik bilgi, riskler). En üste tarih yaz.",
        "baglam": "videolar",
    },
    "denetim": {
        "ad": "Kanal denetimi", "grup": "Analiz", "beceriler": ["yt-audit"],
        "aciklama": "Paketleme, tutarlılık ve ilk saniyeler açısından kanalı denetler, önce neyin düzeltileceğini söyler.",
        "video": None, "girdi": ("Odak (isteğe bağlı)", False),
        "cikti": "analiz/raporlar/denetim-{gun}.md",
        "gorev": "yt-audit becerisini uygula. Kanal linki CLAUDE.md'de; herkese açık sayfayı WebFetch ile okuyabilirsin, "
                 "Studio'ya girme. Yerel dosyalardaki senaryo/paketleri de denetle. Raporu {cikti_tam} dosyasına yaz.",
    },
    "rakip": {
        "ad": "Niş araştırması", "grup": "Analiz", "beceriler": ["yt-viral"],
        "aciklama": "Nişte gerçekten işe yarayan videoları bulur, kanal ortalamasını ne kadar aştıklarına göre sıralar.",
        "video": None, "girdi": ("Arama konusu / rakip kanallar (isteğe bağlı)", False),
        "cikti": "fikirler/nis-arastirmasi-{gun}.md",
        "gorev": "yt-viral becerisini uygula (WebSearch/WebFetch ile). Rakam uydurma; bulamadığın rakamı 'bilinmiyor' yaz. "
                 "Sonucu ve çıkardığın formülleri {cikti_tam} dosyasına yaz; kanala uyan 3 fikri ayrıca listele.",
    },
    "yorum": {
        "ad": "Yorumlara cevap", "grup": "Yayın", "beceriler": ["yt-comment"],
        "aciklama": "Yapıştırdığın yorumları önceliklendirir ve kanalın sesiyle cevap taslakları yazar. Hiçbir şey göndermez.",
        "video": "secmeli", "girdi": ("Yorumları buraya yapıştır", True),
        "cikti": "analiz/raporlar/yorum-cevaplari-{zaman}.md",
        "gorev": "yt-comment becerisiyle aşağıdaki yorumlara cevap taslakları yaz ve {cikti_tam} dosyasına kaydet. "
                 "Hiçbir yere gönderme.",
    },
    "kurgu": {
        "ad": "Kayıt temizliği", "grup": "Üretim", "beceriler": ["yt-edit"],
        "aciklama": "Ses kaydının metninden ölü boşlukları, dolgu kelimeleri ve tekrarları zaman koduyla listeler.",
        "video": "gerekli", "girdi": ("Kaydın zaman kodlu metni (transkript)", True),
        "cikti": "videolar/{v}/kurgu.md",
        "gorev": "yt-edit becerisini uygula; girdideki transkripti videonun klasörüne transkript.txt olarak kaydet ve "
                 "`python .claude/skills/yt-edit/deadair.py` ile işle. Kesim listesini {cikti_tam} dosyasına yaz.",
    },
    "shorts": {
        "ad": "Uzun videodan Shorts", "grup": "Uzun video", "beceriler": ["yt-shorts"],
        "aciklama": "Uzun bir videonun metninden kendi başına durabilen Shorts anlarını bulur ve yazar.",
        "video": None, "girdi": ("Uzun videonun transkripti", True),
        "cikti": "fikirler/shorts-adaylari-{zaman}.md",
        "gorev": "yt-shorts becerisini girdideki transkripte uygula, sonucu {cikti_tam} dosyasına yaz.",
    },
    "bolumler": {
        "ad": "Bölümler (chapters)", "grup": "Uzun video", "beceriler": ["yt-chapters"],
        "aciklama": "Uzun video transkriptinden YouTube kurallarına uyan bölüm listesi yazar.",
        "video": "secmeli", "girdi": ("Zaman kodlu transkript", True),
        "cikti": "fikirler/bolumler-{zaman}.md",
        "gorev": "yt-chapters becerisini uygula (`python .claude/skills/yt-chapters/chapters.py`), sonucu {cikti_tam} dosyasına yaz.",
    },
    "senaryo_uzun": {
        "ad": "Serbest senaryo / kanca (yt-script)", "grup": "Uzun video", "beceriler": ["yt-script"],
        "aciklama": "Ham bir fikirden 21 kalıpla kanca seçenekleri ve tam senaryo yazar (uzun format için).",
        "video": None, "girdi": ("Fikir", True),
        "cikti": "fikirler/senaryo-taslagi-{zaman}.md",
        "gorev": "yt-script becerisini girdideki fikre uygula (Türkçe kanal için hookscore.py --tr). Sonucu {cikti_tam} dosyasına yaz.",
    },
}

_kilit = threading.Lock()   # sıranın kendisini korur
_aktif = {"is": None}       # şu an çalışan iş (özet)
_kuyruk = []                # sırada bekleyen işler: (exe, kanal, is, istem)
SIRA_SINIRI = 5


def claude_bin():
    for c in (shutil.which("claude"), str(Path.home() / ".local" / "bin" / "claude.exe"),
              str(Path.home() / ".local" / "bin" / "claude")):
        if c and Path(c).exists():
            return c
    return None


def liste():
    return {"claude": bool(claude_bin()), "aktif": _aktif["is"],
            "sira": [{a: j[a] for a in ("id", "ad", "video")} for _, _, j, _ in _kuyruk],
            "ajanlar": [{"id": k, **{a: v for a, v in d.items() if a in ("ad", "grup", "aciklama", "beceriler", "video")},
                         "girdi": list(d["girdi"]) if d.get("girdi") else None} for k, d in AJANLAR.items()]}


def is_klasoru(k):
    d = KANALLAR / k / "isler" / "ajan"
    d.mkdir(parents=True, exist_ok=True)
    return d


def isler(k, video=None, ajan=None, n=30):
    out = []
    for p in sorted(is_klasoru(k).glob("*.json"), reverse=True):
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if (video and j.get("video") != video) or (ajan and j.get("ajan") != ajan):
            continue
        canli = {(_aktif["is"] or {}).get("id")} | {q[2]["id"] for q in _kuyruk}
        if j.get("durum") in ("calisiyor", "sirada") and j["id"] not in canli:
            j["durum"], j["uyari"] = "hata", "Yarıda kaldı (panel kapatıldı ya da yeniden başlatıldı)"
        out.append(j)
        if len(out) >= n:
            break
    return out


def _kaydet(k, j):
    (is_klasoru(k) / f"{j['id']}.json").write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")


def _istem(k, aid, video, girdi, baglam_metni, cikti_tam):
    d = AJANLAR[aid]
    simdi = dt.datetime.now()
    parcalar = [
        "Bu klasör kullanıcının YouTube yönetim üssü. Yerel yönetim panelinden BAŞSIZ çalıştırıldın: kullanıcıya soru "
        "soramazsın, cevap bekleyemezsin.",
        f"Kanal klasörü: Kanallar/{k}/. Önce Kanallar/{k}/CLAUDE.md, kanal/konsept.md, kanal/ogrenilenler.md ve "
        "kanal/voice.md dosyalarını oku; kanalın dilinde (Türkçe) yaz.",
        "Kurallar: Rakam, sonuç veya kaynak uydurma. Hiçbir şeyi YouTube'a yükleme veya yayınlama. Tarayıcı kullanma. "
        "Hiçbir dosyayı silme. Becerinin 'kullanıcıya sor' dediği yerde makul bir varsayım yap ve sonda 'Varsayımlar' "
        "başlığıyla yaz. Python araçlarını `python` ile çalıştır. Beceri talimatlarında 'ship it, or change it?' gibi "
        "kapanış sorusu varsa özetin son satırına Türkçe olarak yaz.",
        f"Bugün: {simdi:%Y-%m-%d %A}.",
        f"Görev: {d['ad']}." + (f" Kullanılacak beceriler: {', '.join(d['beceriler'])} (Skill aracıyla yükle, talimatlarına uy)."
                                if d["beceriler"] else ""),
    ]
    if video:
        parcalar.append(f"Video klasörü: Kanallar/{k}/videolar/{video}/")
    parcalar.append(d["gorev"].replace("{cikti_tam}", cikti_tam or "(serbest)"))
    if baglam_metni:
        parcalar.append("Panel verisi (veritabanından):\n" + baglam_metni)
    if girdi:
        parcalar.append("Kullanıcının girdisi:\n<<<\n" + girdi.strip() + "\n>>>")
    parcalar.append("İş bitince 5-10 satırlık Türkçe bir özet yaz: ne ürettin, hangi dosyaya, kullanıcı neye karar vermeli.")
    return "\n\n".join(parcalar)


_bitince = {}  # is id → iş başarıyla bitince çağrılacak fonksiyon(is)


def baslat(k, aid, video=None, girdi="", baglam_metni="", bitince=None, kaynak="kullanici"):
    if aid not in AJANLAR:
        raise ValueError("Bilinmeyen ajan")
    d = AJANLAR[aid]
    if d["video"] == "gerekli" and not video:
        raise ValueError("Bu ajan için video seç")
    if d.get("girdi") and d["girdi"][1] and not (girdi or "").strip():
        raise ValueError(f"'{d['girdi'][0]}' alanı gerekli")
    if aid == "senaryo" and not video and not (girdi or "").strip():
        raise ValueError("Video seç ya da konu yaz")
    exe = claude_bin()
    if not exe:
        raise RuntimeError("claude komutu bulunamadı (Claude Code kurulu olmalı)")
    simdi = dt.datetime.now()
    cikti = d["cikti"].format(v=video or "", gun=f"{simdi:%Y-%m-%d}", zaman=f"{simdi:%Y%m%d-%H%M}") if d["cikti"] else None
    cikti_tam = f"Kanallar/{k}/{cikti}" if cikti else None
    j = {"id": f"{simdi:%Y%m%d-%H%M%S}-{aid}-{uuid.uuid4().hex[:4]}", "ajan": aid, "ad": d["ad"], "kanal": k,
         "video": video, "girdi": girdi or "", "cikti": cikti, "durum": "calisiyor",
         "baslangic": simdi.isoformat(timespec="seconds"), "bitis": None, "sonuc": "", "maliyet_usd": None,
         "kaynak": kaynak}
    if bitince:
        _bitince[j["id"]] = bitince
    istem = _istem(k, aid, video, girdi, baglam_metni, cikti_tam)
    with _kilit:
        if _aktif["is"]:
            if len(_kuyruk) >= SIRA_SINIRI:
                raise RuntimeError(f"Sıra dolu ({SIRA_SINIRI} iş bekliyor); biri bitince tekrar dene")
            j["durum"], j["sira"] = "sirada", len(_kuyruk) + 1
            _kuyruk.append((exe, k, j, istem))
            _kaydet(k, j)
            return j
        _baslat_is(exe, k, j, istem)
    return j


def _baslat_is(exe, k, j, istem):
    """_kilit tutulurken çağrılır."""
    j["durum"], j["baslangic"] = "calisiyor", dt.datetime.now().isoformat(timespec="seconds")
    j.pop("sira", None)
    _aktif["is"] = {a: j[a] for a in ("id", "ad", "kanal", "video", "baslangic")}
    _kaydet(k, j)
    threading.Thread(target=_calistir, args=(exe, k, j, istem), daemon=True).start()


def _calistir(exe, k, j, istem):
    try:
        args = [exe, "-p", "--output-format", "json", "--permission-mode", "acceptEdits",
                "--no-session-persistence", "--allowedTools", *IZINLI, "--disallowedTools", *YASAK]
        # Ajanın `python` komutu panelin Python'una gitsin (Windows Store kısayolu yerine)
        pydir = str(Path(sys.executable).parent)
        env = {**os.environ, "PYTHONIOENCODING": "utf-8",
               "PATH": pydir + os.pathsep + str(Path(pydir) / "Scripts") + os.pathsep + os.environ.get("PATH", "")}
        r = subprocess.run(args, cwd=ROOT, input=istem, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=ZAMAN_ASIMI, env=env,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            out = json.loads(r.stdout)
            j["sonuc"] = out.get("result") or ""
            j["maliyet_usd"] = out.get("total_cost_usd")
            hata = out.get("is_error") or r.returncode != 0
        except json.JSONDecodeError:
            j["sonuc"] = (r.stdout or "")[-4000:] + ("\n" + r.stderr[-2000:] if r.stderr else "")
            hata = True
        j["durum"] = "hata" if hata else "bitti"
        d = AJANLAR[j["ajan"]]
        if not hata and j["cikti"]:
            p = KANALLAR / k / j["cikti"]
            if not p.exists():
                j["durum"], j["uyari"] = "hata", f"Beklenen dosya oluşmadı: {j['cikti']}"
            elif d.get("json"):
                try:
                    veri = json.loads(p.read_text(encoding="utf-8"))
                    eksik = [a for a in d["json"] if a not in veri]
                    if eksik:
                        j["durum"], j["uyari"] = "hata", "JSON'da eksik alan: " + ", ".join(eksik)
                except json.JSONDecodeError as e:
                    j["durum"], j["uyari"] = "hata", f"JSON okunamadı: {e}"
    except subprocess.TimeoutExpired:
        j["durum"], j["sonuc"] = "hata", "Zaman aşımı (30 dk)"
    except Exception as e:  # noqa: BLE001
        j["durum"], j["sonuc"] = "hata", f"{type(e).__name__}: {e}"
    finally:
        j["bitis"] = dt.datetime.now().isoformat(timespec="seconds")
        geri = _bitince.pop(j["id"], None)
        if geri and j["durum"] == "bitti":
            try:
                geri(j)
            except Exception as e:  # noqa: BLE001
                j["uyari"] = f"Sonuç uygulanamadı: {e}"
        _kaydet(k, j)
        with _kilit:
            _aktif["is"] = None
            if _kuyruk:
                _baslat_is(*_kuyruk.pop(0))
