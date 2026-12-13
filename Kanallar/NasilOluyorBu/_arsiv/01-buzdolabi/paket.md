# 01 — Paket (yüklemeden önce)

> Makine okunur hali: `paket.json`. Başlık adayları: `basliklar.txt`.

## Başlık
**Buzdolabı Nasıl Çalışır? 4 Adımda Soğutma Döngüsü** (49 karakter)

**Kapak yazısı:** SOĞUK ÜRETMEZ — başlıkla ortak kelime yok, animasyonun açılış kartıyla aynı mesaj.

### Puanlama (title.py kuralları, elle uygulandı — araç bu ortamda çalışmadı)
| Başlık | Karakter | Puan | Sorun |
|---|---|---|---|
| **Buzdolabı Nasıl Çalışır? 4 Adımda Soğutma Döngüsü** | 49 | 94 (kapakla 98) | mobilde "Buzdolabı Nasıl Çalışır? 4 Adımda..." — konu korunuyor |
| Buzdolabının Arkası Neden Sıcak? | 32 | 94 | sayı yok |
| Buzdolabı Soğutmaz, Isı Taşır: 4 Adımda Döngü | 46 | 94 | mobilde kesilir |
| Buzdolabı Aslında Bir Isı Pompası | 33 | 90 | sayı yok |
| Buzdolabı Soğuk Üretmez: Isıyı Nasıl Taşır? | 43 | 80 | mobilde kesilir, sayı yok |
| Buzdolabının İçi Soğuk, Arkası Neden Sıcak? | 44 | 80 | mobilde kesilir, sayı yok |
| Buzdolabı Nasıl Soğutur? Aslında Soğuk Üretmiyor | 48 | 76 | mobilde kesilir, sayı yok |
| Buzdolabı Soğuk Üretmiyor, Isıyı Dışarı Atıyor | 46 | 76 | mobilde kesilir, sayı yok |
| Buzdolabı Nasıl Soğutur? Kompresörün Görevi | 43 | 76 | mobilde kesilir, sayı yok |
| Buzdolabı Nasıl Çalışır? Soğuk Değil Isı Taşır | 46 | 76 | mobilde kesilir, sayı yok |

**Neden bu:** En yüksek puanlılar arasında en çok aranma ihtimali olan soruyu ("buzdolabı nasıl çalışır") birebir taşıyan tek başlık. "4" somut sayı, ve videodaki 4 adımlı döngüye karşılık geliyor.

## Açıklama
```
Buzdolabı nasıl çalışır, nasıl soğutur? Kısa cevap: soğuk üretmez, içerideki ısıyı alıp dışarı taşır.
Buharlaşma, sıkıştırma, yoğuşma, basınç düşmesi: buzdolabının soğutma döngüsü 4 adımda.

Soğutucu akışkan buzdolabının içinde buharlaşırken ısıyı emer. Kompresör gazı sıkıştırıp sıcaklığını artırır, yoğuşturucu borular bu ısıyı odaya verir ve gaz yeniden sıvıya döner. Kılcal boru basıncı düşürür, sıvı soğur ve döngü yeniden başlar. Yani buzdolabı bir ısı pompasıdır; arkasının ya da yanlarının sıcak olmasının nedeni de bu.

Kaynaklar:
- Penn State EGEE 102 — 6.4 Refrigerators: https://courses.ems.psu.edu/egee102/book/export/html/2402
- US 6438978 (USPTO): https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6438978
- US 4910972 (USPTO): https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4910972
- US 5904049 (USPTO): https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5904049

#buzdolabı #nasılçalışır #bilim #fizik #shorts
```

## Etiketler / hashtag
```
buzdolabı nasıl çalışır, buzdolabı nasıl soğutur, buzdolabi nasil calisir, buzdolabı, buzdolabı kompresörü, kompresör nasıl çalışır, soğutma döngüsü, buhar sıkıştırmalı soğutma, ısı pompası, soğutucu akışkan, kılcal boru, yoğuşturucu, buzdolabının arkası neden sıcak, nasıl oluyor bu
```
Hashtag: #buzdolabı #nasılçalışır #bilim #fizik #shorts

**Oynatma listesi:** Evdeki Aletler Nasıl Çalışır?

## Sorgu testi
| Hedef sorgu | Başlıkta | İlk 2 satırda |
|---|---|---|
| buzdolabı nasıl çalışır | ✅ | ✅ |
| buzdolabı nasıl soğutur | ✅ ("buzdolabı nasıl" + "soğutma") kısmen | ✅ |
| buzdolabı soğutma döngüsü | ✅ | ✅ |

Not: Arama hacmi verisi yok; sorgular tahmin. "buzdolabının arkası neden sıcak" etiket olarak var ama başlıkta olmadığı için hedef sorgu yapılmadı (alternatif başlık 2 bunu hedefler).

## Yükleme kontrol listesi
- [ ] Kaynaklar doğrulandı
- [ ] Son cümle köprü cümlesi
- [ ] Görünürlük: Özel olarak yüklenip kontrol edildi
- [ ] Yayın tarihi `fikirler/havuz.md`'ye işlendi
