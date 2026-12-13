# Üretim notları

Video üretiminde fark edilen hatalar ve bir sonraki videoda uygulanacak düzeltmeler.
Bunlar izleyici verisi değil, üretim kontrolünden çıkan gözlemlerdir. Veriye dayalı dersler `ogrenilenler.md`'de.
Senaryo, kurgu ve video motoru (`motor/`) işinden önce okunur.

## 02-asansor (13 Aralık 2026 · olduğu gibi yayınlandı, bilerek dokunulmadı)

| # | Hata | Nerede | Sonraki videoda |
|---|---|---|---|
| 1 | İlk karede kanca yazısı soluk; yaklaşık 0,3 sn'de tam beliriyor. Shorts akışında görünen ilk kare bu. | `sahne_asansor.py` `ciz_kanca` (fade-in) | Kanca yazısı 0. karede %100 görünür olmalı. Fade-in yok, istenirse sadece "pop" ölçek efekti. |
| 2 | İp kesilince kabin hiç kıpırdamıyor; "düşmezsin" vaadi görsel olarak kanıtlanmıyor. | s0, ip kesme anı | Kancadaki iddia ekranda **gösterilmeli**: kısa sarsılma veya az düşüp yakalanma. |
| 3 | Kanca süresince ekranın alt %40'ı boş koyu alan (altyazı 2. cümlede başlıyor, nesne küçük). | s0 kamera (z=0.9) | Kancada ana nesne ekranın en az yarısını kaplamalı; kamera yakın başlamalı. |
| 4 | Kesme algılayıcı tüm videoda yalnızca 1 kesme buldu (dakikada 1,6). Referanslar dakikada 11–17. Açı değişimleri aynı koyu zeminde olduğu için düşük kontrastlı. | Tüm sahneler | Her cümle değişiminde görsel olarak **belirgin** fark: farklı zemin rengi/ölçek/yakın plan-geniş plan sıçraması, 3–4 sn'de bir. `panel/analiz.py` ile render sonrası ölç; hedef dakikada ≥10. |
| 5 | Ses kaydında cümle arası ve cümle içi duraklamalar aynı uzunlukta (~0,45 sn) çıktı; otomatik cümle sınırı bulma sınırda kaldı, sınırlar elle verildi (`sureler.json`). | ElevenLabs çıktısı | Seslendirmede cümle aralarına ~1 sn boşluk bırak (ElevenLabs'te cümle arasına `<break time="1s"/>` ya da ayrı paragraf). |
| 6 | Paralel render (Pool) sahneye yanlış motor kopyasını veriyordu; taslakta altyazılar buzdolabından geldi. **Düzeltildi** (`make_video.py` `_Motor`). | motor | Kontrol karelerini her zaman **bitmiş mp4'ten** çıkar; `--stills` tek süreçte çalıştığı için bu tür hatayı göstermez. |
| 7 | Seri sırası: asansör sonunda "1854 hikâyesi bir sonraki videoda" diyor. Otis videosu henüz yok. | yayın sırası | Köprü vaadi veren video yayınlanmadan önce eşinin senaryosu en azından hazır olmalı; mümkünse 2–3 gün içinde yayınlanmalı. |

## Genel kontrol listesi (her video render sonrası)
- [ ] 0. kare: kanca yazısı tam okunur, ana nesne büyük.
- [ ] İlk 2 sn içinde ekranda bir olay (hareket/kesme/renk değişimi).
- [ ] `analiz.py` → dakikada kesme ≥ 10, ilk kesme ≤ 2 sn.
- [ ] Bitmiş mp4'ten 8–10 kare çıkarılıp metinler kontrol edildi.
- [ ] Köprü verilen videonun yayın tarihi planda var.

## 03-titanik (13 Aralık 2026) — kontrol listesi uygulandı
| Ölçüm | 02-asansor | 03-titanik | Hedef |
|---|---|---|---|
| 0. kare kanca yazısı | soluk | tam | tam |
| İlk algılanan kesme | 1,77 sn | 1,27 sn | ≤ 2 sn |
| Dakikada kesme (`analiz.py`) | 1,6 | 11,8 | ≥ 10 |
| Süre | 37,7 sn | 30,6 sn | 25–35 sn |

Yeni dersler:
- Kesme algılayıcı (sahne skoru > 0,3) yalnızca zemin rengini değiştirmeyi koyu→koyu geçişlerde yakalamıyor. **Kesmede kamera açısı/ölçek de değişmeli** (aynı kesit çizimi aynı yerde kalırsa sayılmıyor).
- ElevenLabs'te cümle arası boşluk yine ~0,45 sn çıktı (Murat sesi). Sınırlar ses parçalarından elle eşlendi; `gorev.json` → `segmentler` alanı altyazıyı parça zamanına bağlıyor (daha doğru senkron).
- Motor: ses videodan kısaysa artık sessizlikle uzatılıyor (`apad`); son kart kesilmiyor.
