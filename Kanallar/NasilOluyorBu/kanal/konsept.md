# Konsept — Nasıl Oluyor Bu?

## Kimlik
Günlük hayatta kullandığımız şeylerin içini açıp nasıl çalıştığını gösteriyoruz. Buzdolabından telefon ekranına kadar, her videoda tek bir soru ve net bir cevap.

## Her videonun formülü
- **Tek soru.** Başlık ve ilk cümle aynı soruyu sorar.
- **"Aha" açısı.** Çoğu insanın yanlış bildiği ya da hiç düşünmediği bir nokta (örn. "buzdolabı soğuk üretmez, ısıyı taşır").
- **Net cevap.** Video bittiğinde izleyici mekanizmayı bir arkadaşına anlatabilmeli.
- **Köprü.** Son cümle bir sonraki videoya bağlanır (buzdolabı → klima).

## Seriler (her biri bir oynatma listesi)
Kanal tek bir oynatma listesinden değil, birkaç seriden ilerler. Her video tam olarak bir seriye aittir; paket ajanı `oynatma_listesi` alanına seri adını yazar.
Plan ajanı her hafta serileri dönüşümlü dağıtır, sonra izlenme verisine göre iyi giden serilere daha çok gün verir (kural aşağıda).

| Seri (oynatma listesi) | Kapsam | Havuz |
|---|---|---|
| **Evdeki Aletler Nasıl Çalışır?** | Ev aletleri ve gündelik eşya | 01 buzdolabı, 02 klima, 03 mikrodalga, 06 su ısıtıcısı, 09 tuvalet rezervuarı |
| **Şehrin Makineleri ve Dev Yapılar** | Asansör, köprü, tünel, ünlü yapılar (adı bilinen yer/yapı) | 05 asansör, 11 Otis, 10 Avrasya Tüneli, 12 Marmaray, 13 1915 Çanakkale Köprüsü, 15 Ayasofya |
| **Cebimizdeki Teknoloji** | Telefon, kart, navigasyon, internet | 04 telefon ekranı, 07 temassız kart, 08 navigasyon |
| **Araçlar Nasıl Çalışır?** | Araba, tren, uçak, gemi (Titanik gibi ünlü örnekler dahil) | 14 Titanik |
| _Askeri Teknoloji (test, onaya bağlı)_ | Tank, denizaltı, uçak gemisi — sadece genel mekanizma ve tarih | — |

**Seri kuralları**
- Bir hafta içinde aynı seriden en fazla 3 Short.
- Köprü verilen video (sonunda "sıradaki videoda" denen) en geç 3 gün içinde yayınlanır.
- Ağırlıklandırma: en az 3 videosu yayınlanmış ve 48 saati dolmuş seriler, Short başına medyan görüntülenmeye göre sıralanır. En iyi seri haftada +1 gün alır, en kötüsü −1 (en az 1 kalır). Verisi olmayan seri eşit pay alır.
- Uzun video (ayda 1): en iyi giden serinin en iyi Short konusu derinleştirilir; o seriden Short'lar fragman olarak kullanılır.
- Askeri teknoloji: YouTube silah yapımı/değiştirme anlatan içeriği kaldırır, silah odaklı içerikte reklamı kısıtlayabilir. Bu seride sadece araç/sistem mekanizması (tank paleti, denizaltı nasıl dalar) ve tarih anlatılır; silahın yapımı, parçaları, değiştirilmesi anlatılmaz. Başlamadan önce kullanıcı onayı.

## Ton
- Merak uyandıran, sade, samimi. Ders anlatır gibi değil, "bak şuna" der gibi.
- Teknik terim gerekiyorsa bir kez söylenir ve hemen günlük dille açıklanır.
- Abartı sıfatları yok ("inanılmaz", "şok olacaksınız"). Merak, olgunun kendisinden gelir.

## Hedef kitle
<doldurulacak — yaş aralığı, ne bildiği, neden izlediği>

## Format
- Shorts: 8 cümle, ~30–45 sn, 9:16, animasyon/görsel anlatım.
- Uzun video: ayda 1–2, Shorts'ta iyi tutan konuların derinleştirilmiş hali.

## Yasak konular / iddialar
<doldurulacak>
- Doğrulanmamış hiçbir olgu.
- Sağlık/güvenlik konusunda tavsiye niteliğinde iddia (örn. "mikrodalga zararsızdır") ancak güvenilir kaynakla.

## Görseller
- Profil resmi: yüklü (dişli çark içinde soru işareti).
- Banner: `Banner.png` (2560x1440) — henüz yüklenmedi.
