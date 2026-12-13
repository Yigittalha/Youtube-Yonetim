# Durum — 2026-12-13 (Pazar)

## Şu an
- **01-buzdolabi** yüklemeye hazır: mp4, senaryo, kaynaklar, paket hazır. Plan: **Pzt 14 Aralık 19:00** (yarın). Henüz yüklenmedi; `paket.md` kontrol listesinin hiçbir kutusu işaretli değil.
- **02-asansor** senaryosu onaylandı, kaynakları ✅, paketi hazır; ses kaydı ve animasyon yok. Plan: **Pzt 28 Aralık 19:00**.
- Yayın düzeni Pzt/Çar/Cum 19:00. Yayınlanmış video, analiz verisi ve rapor yok (`analiz/` boş).

## Sıradaki 3 adım
1. **Kullanıcı (bugün):** 01'in kancasına ve başlığına karar ver (bkz. Dikkat 1–2). Sonra videoyu Studio'ya *Özel* yükle, kontrol et, 14 Aralık 19:00'a zamanla. `paket.md` kontrol listesini işaretle.
2. **Claude (`/nob-senaryo`, bugün/yarın) → Kullanıcı (kayıt):** Klima (havuz #02) için `videolar/03-klima/` aç: kaynaklar + 8 cümlelik senaryo. Buzdolabı "sıradaki videoda klima" dediği için klima **Çar 16, en geç Cum 18 Aralık**'ta çıkmalı.
3. **Claude (`/nob-analiz`, 15–16 Aralık):** Buzdolabının 24–48 saatlik Studio verisini oku, `analiz/raporlar/01-buzdolabi-2026-12-1x.md` yaz, ogrenilenler.md'yi güncelle.

## Dikkat
1. **Kanca çelişkisi:** Panelde seçilen kanca "Buzdolabın soğuk üretmiyor. Peki nasıl soğutuyor?" (soru; "Buzdolabın" yazım hatası var). Ama render edilmiş mp4 ve senaryo "Buzdolabı aslında soğuk üretmiyor." (iddia) ile açılıyor. Kanca test planında 01 iddia, 02 soru olacaktı. Soruya geçilirse video yeniden render edilmeli ve hipotez test edilemez. Seçim nedeni olarak "aa" yazılmış.
2. **Başlık uyuşmazlığı:** Panelde "Buzdolabı nasıl soğutur?", `paket.md`'de "Buzdolabı Nasıl Çalışır? 4 Adımda Soğutma Döngüsü". Hangisi yüklenecek?
3. **Klima riski:** Klimanın klasörü, senaryosu ve kaynağı yok. 16 Aralık'a 3 gün var. Yetişmezse köprü cümlesi boşa düşer.
4. **Otis riski:** Asansör (28 Aralık) Otis videosuna (havuz #11) köprü veriyor. Otis'in klasörü yok ve 30 Aralık'a hazır olmalı. Hazır olmazsa asansör de ertelenmeli. Otis'teki açık olgular (balta/bıçak, Barnum'un rolü, satışlar) hâlâ doğrulanmadı.
5. **Boş slotlar:** 21–25 Aralık'a video atanmadı. "İlk hafta 3–4 Short" hedefi tek hazır videoyla karşılanamıyor.
6. **Kayıt tutarsızlıkları:** Panelde 02'nin durumu "senaryo", havuzda "kayıtta". Kanca ajanı (`isler/ajan/…kanca-a885`) hâlâ "çalışıyor" görünüyor ama `kancalar.json` yazılmış. `voice.md` hâlâ boş şablon, konsept.md'de hedef kitle doldurulmamış.
