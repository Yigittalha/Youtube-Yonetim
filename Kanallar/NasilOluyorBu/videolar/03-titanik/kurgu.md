# Kurgu planı — 03 · Titanik

Hedef: ~32 sn, **dakikada ≥ 12 belirgin kesme** (her cümlede 1–2 çekim), her kesmede zemin/ölçek değişir.
Görsel dil: yandan kesit gemi (16 bölme), gece okyanusu; "plan" çekimlerinde koyu lacivert yerine **açık mavi teknik çizim zemini** (kontrast için); 1912 hissi için sınırlı sepya. Altyazı: 1–2 kelimelik büyük konturlu, aktif kelime sarı (asansörle aynı yapı). Hiçbir referans görüntü kullanılmaz; her şey çizim.

| # | Söz | Çekim A | Çekim B (kesme) | Ekran yazısı |
|---|---|---|---|---|
| 1 | Titanik'i dev bir yarık batırdı sanıyorsun. | **0. kare:** dev gemi silueti ekranın 2/3'ü, gece, yazı tam görünür | gövde boyunca kırmızı dev yarık çizilir (efsane) | "TİTANİK'İ / DEV BİR YARIK MI / BATIRDI?" |
| 1b | Değil. | **kesme:** yarığa kırmızı ✗ damgası, ekran sarsılır, yarık siliniyor | — | "DEĞİL." (büyük, sıcak turuncu) |
| 2 | Buzdağı birkaç ince yırtık açtı; toplamı bir metrekare kadardı. | **yakın plan** su altı: buzdağı gövdeye sürtünür, aralıklı ince yırtıklar | **kesme (açık mavi zemin):** yırtıklar birleşip 1 m × 1 m kareye dönüşür, yanında insan silueti ölçek | "≈ 1 m²" |
| 3 | Gemi on altı su geçirmez bölmeye ayrılmıştı. | **kesme (teknik çizim zemini):** gemi kesiti, 15 perde soldan sağa tek tek iner | bölmeler 1→16 numaralanır | "16 BÖLME" |
| 4 | Öndeki dördü dolsa bile yüzebilirdi. | ön 4 bölme maviye dolar, gemi hafif burun aşağı ama yüzüyor ✓ | — | "4 DOLARSA → YÜZER ✓" |
| 5 | Ama yırtıklar en az beş bölmeye yayılmıştı. | **kesme (gece, kırmızı alarm):** 5. bölme de dolar, sayaç 4→5 kırmızı | burun belirgin şekilde eğilir | "5 ✗" |
| 6 | Ve duvarlar en üst güverteye kadar çıkmıyordu; burun battıkça su üstten bir sonrakine taştı. | **yakın plan kesit:** perdenin üstü açık, güverteye ulaşmıyor (ok işareti) | **kesme:** gemi eğildikçe su perdenin üstünden 6→7→8'e taşar (buz kalıbı benzetmesi: köşede küçük buz kalıbı ikonu) | "DUVAR TAVANA ULAŞMIYOR" |
| 7 | Yani Titanik'i deliğin boyu değil, yeri batırdı. | **kesme (geniş):** gemi dikleşir, yırtıklar parlayarak beş bölmeyi gösterir | — | başlık: "BOYU DEĞİL, YERİ" (sarı) |
| 8 | Peki neden herkese yetecek filika yoktu? Bir sonraki videoda. | **kesme (sepya 1912):** güvertede filika sırası, birkaç boş vinç (davit) | CTA kartı | "SIRADAKİ: FİLİKALAR NEDEN YETMEDİ?" |

## Kontrol (render sonrası, bitmiş mp4'ten)
- [ ] 0. kare: kanca yazısı tam, gemi büyük.
- [ ] İlk kesme ≤ 2 sn ("Değil." ✗ damgası).
- [ ] `panel/analiz.py` → dakikada kesme ≥ 10.
- [ ] Metinler doğru (bitmiş videodan 8–10 kare).
