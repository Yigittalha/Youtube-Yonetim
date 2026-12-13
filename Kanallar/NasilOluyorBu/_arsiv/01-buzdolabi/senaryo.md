# 01 — Buzdolabı nasıl soğutur?

- **Durum:** pilot üretildi (make_video.py ile animasyon); kaynaklar doğrulandı
- **Format:** Short, 8 cümle · 63 kelime · ~30 sn (MIN_DUR toplamı 30.2 sn)
- **Kanca türü (test):** İddia / Yanlış Bilinen — 02-asansor'daki soru kancasıyla karşılaştırılacak
- **Köprü:** → Klima (havuz #02) — bu videodan hemen sonra yayınlanmalı

## Kanca adayları (hookscore.py --tr)
| Aday | Puan | Formül |
|---|---|---|
| Buzdolabının soğuk ürettiğini mi sanıyorsun? | 46 | Doğrudan Soru |
| Buzdolabın soğuk üretmiyor. Peki nasıl soğutuyor? | 40 | Doğrudan Soru |
| Buzdolabının arkası neden sıcak? | 36 | Doğrudan Soru |
| **Buzdolabı aslında soğuk üretmiyor.** (mevcut) | 34 | Yanlış Bilinen |
| Buzdolabın aslında evini ısıtıyor. | 34 | Yanlış Bilinen |

**Karar: mevcut iddia kancası korunuyor.** Puanı düşük ama ogrenilenler.md'deki hipotez ("soru kancası iddia kancasından daha az kaydırılır") ancak iki tür de denenirse test edilir: 01 = iddia, 02-asansor = soru. Animasyonun açılışı (çarpı atılan buzdolabı + "BUZDOLABI SOĞUK ÜRETMEZ") da bu kancaya göre yapılmış.

## Senaryo (make_video.py içindeki SENTENCES)
| # | Görev | Cümle | EKRANDA (animasyonda) |
|---|---|---|---|
| 1 | Kanca | Buzdolabı aslında soğuk üretmiyor. | Buzdolabı ikonu, kırmızı çember + çizgi; "BUZDOLABI / SOĞUK / ÜRETMEZ" |
| 2 | Yanlış bilinen → doğru | O sadece ısıyı içeriden alıp dışarı taşıyor. | Döngü diyagramı; içeriden odaya sarı ısı yayı; "ISI TAŞINIR" |
| 3 | Mekanizma | İçindeki soğutucu sıvı buharlaşırken ısıyı emer. | Buharlaştırıcı parlar, içeri ısı okları; "1 · BUHARLAŞMA" |
| 4 | Mekanizma | Kompresör gazı sıkıştırır ve sıcaklığını artırır. | Kompresör döner, parçacıklar kızarır; "2 · SIKIŞTIRMA" |
| 5 | Mekanizma | Arkadaki borularda ısı odaya verilir ve gaz yeniden sıvıya döner. | Yoğuşturucu parlar, odaya ısı okları; "3 · YOĞUŞMA" |
| 6 | Mekanizma | Kılcal boru basıncı düşürür, sıvı yine soğur ve döngü tekrar başlar. | Kılcal boru parlar; "4 · BASINÇ DÜŞER" |
| 7 | Aha | Yani buzdolabı bir ısı pompasıdır. Arkası sıcaksa nedeni budur. | Tüm döngü parlar; "ISI POMPASI" |
| 8 | Köprü | Klima da aynı mantıkla çalışır. Sıradaki videoda onu anlatacağım. | Kart: "SIRADAKİ VİDEO — KLİMA NASIL SOĞUTUR?" |

## Okuma metni (kayıt için)
Buzdolabı aslında soğuk üretmiyor.
O sadece ısıyı içeriden alıp dışarı taşıyor.
İçindeki soğutucu sıvı buharlaşırken ısıyı emer.
Kompresör gazı sıkıştırır ve sıcaklığını artırır.
Arkadaki borularda ısı odaya verilir ve gaz yeniden sıvıya döner.
Kılcal boru basıncı düşürür, sıvı yine soğur ve döngü tekrar başlar.
Yani buzdolabı bir ısı pompasıdır. Arkası sıcaksa nedeni budur.
Klima da aynı mantıkla çalışır. Sıradaki videoda onu anlatacağım.

## İnce ayar notları
- C.5 "Arkadaki borularda": bazı modern buzdolaplarında yoğuşturucu arkada değil, altta/yan duvarlarda ve fanlı. Yanlış değil ama "Arkadaki ya da alttaki borularda" daha kesin olur — isteğe bağlı.
- C.7 "Arkası sıcaksa": aynı sebeple "Arkası ya da yanları sıcaksa" düşünülebilir.
