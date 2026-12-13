# YouTube Yönetim Üssü

Kanalları bu klasörden yönetiyoruz: içerik dosyaları `Kanallar/<Kanal>/` altında, video motoru `motor/`,
yerel yönetim paneli `panel/`.

## Panel — çalıştırma

1. Gerekenler (bir kez): Python 3.13, ffmpeg (winget `Gyan.FFmpeg`), ve
   ```
   python -m pip install --user fastapi uvicorn python-multipart pycairo
   ```
2. Başlat: `baslat.bat`'a çift tıkla **ya da**
   ```
   python panel/app.py
   ```
3. Tarayıcıda aç: **http://127.0.0.1:8765** (kapatmak için terminalde Ctrl+C)

Panel yalnızca `127.0.0.1`'e bağlanır; başka bir bilgisayardan ya da başka bir web sitesinden gelen istekleri
reddeder. Hiçbir dosyayı silmez. Veriler her kanalın kendi klasöründe: `Kanallar/<Kanal>/panel.db`.

### Sayfalar
| Sayfa | Ne yapar |
|---|---|
| Durum | Durum sayaçları, haftalık plan, yapılacaklar, son yayınlar, **Claude notları** (`kanal/durum.md`; "Güncelle" ile Claude yazar) |
| Claude ajanları | 14 ajan (yt-* ve nob-* skill'leri) panelden çalışır; son çalışmalar, sonuçlar, maliyet |
| Referanslar | `referans/` klasöründeki videoların yapı analizi (süre, kesme sıklığı, ilk 3 sn, yazı yoğunluğu tahmini) → `<ad>.stil_ozeti.json`. İçerik saklanmaz. |
| Yeni video | Konu + referans → `isler/` klasörüne görev JSON'u; "Senaryo yazdır" ile nob-senaryo çalışır |
| Videolar | Liste → video sayfası: izle, 1-5 yıldız + etiket ile puanla, özgünlük listesi, Claude ile paket/kanca üret |
| Kanca testi | 2-3 açılış seçeneğini yan yana koy (senaryodan ya da Claude'un puanlı adaylarından), seçimini ve nedenini kaydet |
| Takvim | Yayın düzeni (günler + saat), "Boş günlere dağıt", "Claude ile planla" (yt-plan önerisi → seçilenleri işle), 4 haftalık takvim |
| Performans | Yayınlanmış videolar: Studio CSV (özet tablo / tutma eğrisi) ya da elle giriş; grafikler; **Özet üret** → `kanal/ogrenilenler.md` içindeki otomatik bölüm |
| Yükleme ekranı | Manuel (varsayılan): kopyala düğmeli Studio form alanları + adım listesi. Otomatik (isteğe bağlı): resmi API ile tek video, gizli. Her iki modda "Yüklendi". |

Video durumları: `fikir → senaryo → üretildi → yüklemeye hazır → yüklendi (gizli) → yayınlandı`.
Özgünlük kontrol listesi tamamlanmadan "yüklemeye hazır" olmaz.

### Claude ajanları nasıl çalışır
- Panel, bu bilgisayardaki `claude` komutunu (Claude Code) arka planda `claude -p` ile, proje klasöründe çalıştırır.
  Kullanım Claude hesabından düşer; her çalışmanın süresi ve maliyeti Ajanlar sayfasında görünür.
- Aynı anda tek ajan çalışır. Kayıtlar: `Kanallar/<Kanal>/isler/ajan/*.json`.
- Ajana izin verilen araçlar: dosya okuma/yazma, web araması, `python` araçları. Tarayıcı (Studio), silme, git, curl kapalı.
  Ajanlar hiçbir şeyi yüklemez veya yayınlamaz.
- Sonuçlar dosyaya yazılır ve panelde **öneri** olarak görünür:
  `videolar/<v>/paket.json` → yükleme formu, `videolar/<v>/kancalar.json` → kanca testi,
  `kanal/yayin_plani.json` → takvim, `kanal/durum.md` → Claude notları, raporlar → `analiz/raporlar/`.
  Formdaki ✦ işaretli alanlar Claude'dan gelir; kaydetmek senin tıklamanla olur.

## Video motoru

```
python motor/make_video.py Kanallar/NasilOluyorBu/videolar/01-buzdolabi/01-buzdolabi.mp4 ^
       --task Kanallar/NasilOluyorBu/videolar/01-buzdolabi/gorev.json ^
       --audio ses.wav --auto-durations
```
- `--task`: cümleler, aşama başlıkları, kanca yazısı, CTA ve marka JSON'dan okunur (yoksa pilot buzdolabı içeriği).
- `--auto-durations`: ses kaydındaki duraklamalardan cümle sürelerini bulur (altyazı sesle senkron). Kayıtta
  cümleler arasında kısa (≈0,3 sn) duraklama bırak.
- `--stills 1,10,20`: video yerine o saniyelerde PNG kare üretir (hızlı kontrol).
- Şu an tek sahne var: `buzdolabi`. Yeni konular için yeni sahne çizimi eklenir.

## Otomatik yükleme (isteğe bağlı) — Google Cloud / OAuth kurulumu

Kurulmazsa panelde "OTOMATİK YÜKLE" düğmesi pasif kalır; manuel yükleme her zaman çalışır.

1. Kütüphaneler:
   ```
   python -m pip install --user google-api-python-client google-auth-oauthlib
   ```
2. https://console.cloud.google.com → yeni proje (örn. "kanal-paneli").
3. **APIs & Services → Library → "YouTube Data API v3" → Enable.**
4. **OAuth consent screen**: User type *External*, uygulama adı ver, kendi e-postanı ekle;
   **Scopes**: `.../auth/youtube.upload` ve `.../auth/youtube.readonly` ekle; **Test users**: videoyu yükleyecek Google hesabını ekle
   (kanalda Yönetici/Sahip olan hesap). Uygulama "Testing" modunda kalabilir.
5. **Credentials → Create credentials → OAuth client ID → Application type: Desktop app** → JSON'u indir.
6. İndirilen dosyayı **`panel/client_secret.json`** olarak kaydet.
7. Paneli yeniden başlat. İlk otomatik yüklemede tarayıcıda Google'ın kendi izin ekranı açılır; doğru hesabı ve
   **doğru kanalı** seç. Onaydan sonra `panel/token.json` oluşur (sonraki yüklemelerde tekrar sorulmaz).

Notlar:
- Panel yalnızca `youtube.upload` (yükleme) ve `youtube.readonly` (Takvim → "YouTube'dan eşitle": planlı/yayında durumu ve saati) yetkisi ister; video her zaman **private** yüklenir, "çocuklara yönelik değil"
  işaretlenir, yayına almak sana kalır. Her yüklemeden önce onay penceresi çıkar; toplu yükleme yoktur.
- Google, doğrulanmamış (denetimden geçmemiş) API projelerinden yüklenen videoları kendiliğinden gizli
  tutabilir — bu panel zaten gizli yüklediği için sorun değildir; yayına almadan önce Studio'da kontrol et.
- `client_secret.json` ve `token.json` gizlidir: kimseyle paylaşma, `.gitignore`'da.
- Yetkiyi geri almak: https://myaccount.google.com/permissions → uygulamayı kaldır, sonra `panel/token.json`'u sil.
