---
name: nob-analiz
description: >-
  Nasıl Oluyor Bu? kanalında yayınlanmış bir videonun performansını okur (YouTube
  Studio'dan Chrome ile ya da analiz/veriler klasöründen), rapor yazar ve dersleri
  ogrenilenler.md'ye ekler. "Videoyu analiz et", "nasıl gitti", "rakamlara bak",
  "/nob-analiz" denince kullan. Yüklemeden 24–48 saat sonra çalıştırılır.
---

# nob-analiz — Analiz ajanı

Kanal klasörü: `Kanallar/NasilOluyorBu/`. Studio kanal ID: `UC8cZ2pJGkjy9T-TGlhpiGnw`.

## 1. Veriyi al (kolaydan zora)
1. **Klasör:** `analiz/veriler/` içinde bu videoya ait CSV / ekran görüntüsü / not varsa onu oku.
2. **Chrome:** Yoksa Claude in Chrome ile Studio'yu oku (hy356210@gmail.com, Yönetici). Yeni sekme aç:
   `https://studio.youtube.com/channel/UC8cZ2pJGkjy9T-TGlhpiGnw/content/shorts` → videoyu bul → Analizler.
   Sadece **oku**; Studio'da hiçbir şeyi değiştirme. İş bitince sekmeyi kapat.
3. Okuduğun ham rakamları `analiz/veriler/NN-konu-YYYY-MM-DD.md` olarak kaydet (sonradan karşılaştırma için).

Okunacaklar (Shorts):
- Görüntüleme, **izlendi / kaydırıldı** oranı ("Shorts akışında izlemeyi seçenler")
- Ortalama izlenme süresi ve yüzdesi; **tutma grafiğinde kopmanın olduğu saniye**
- Gösterim kaynağı (Shorts akışı / arama / kanal sayfası / dış)
- Beğeni, yorum, paylaşım, abone kazanımı
- Uzun video ise ayrıca: gösterim, tıklama oranı (CTR); retention CSV varsa `python3 .claude/skills/yt-retention/retention.py`

Bir rakam bulunamazsa "veri yok" yaz. **Asla tahmin etme.**

## 2. Raporla
`analiz/raporlar/NN-konu-YYYY-MM-DD.md`:
- Rakam tablosu (ve kaçıncı saatteki veri olduğu)
- **Kopma anı:** tutma grafiği nerede düşüyor → `videolar/NN-konu/senaryo.md`'de o saniyede hangi cümle var (150 kelime/dk ile hesapla). Kancanın kaydırılma oranı ne söylüyor.
- Kanalın önceki videolarıyla karşılaştırma (raporlar klasöründen)
- **Tek bir ana ders** ve **bir sonraki videoda yapılacak tek değişiklik**

## 3. Öğrenilenleri güncelle
`kanal/ogrenilenler.md`:
- Ders en az iki videoda tekrar ettiyse veya rakam açıkça gösteriyorsa → **Kalıcı dersler** tablosuna satır ekle (tarih · video · bulgu · kanıt · bir sonraki videoda).
- Tek videoya dayanıyorsa → **Hipotezler**'e yaz; mevcut bir hipotezi doğruluyor/çürütüyorsa onu güncelle.
- `fikirler/havuz.md`'de videonun durumunu `yayında` yap.

## Dürüstlük
- Küçük sayılarda (örn. <500 görüntüleme) sonuçların gürültülü olduğunu açıkça yaz.
- Korelasyonu sebep gibi sunma.
- Son satır: **bir sonraki video için önerim şu — onaylıyor musun?**
