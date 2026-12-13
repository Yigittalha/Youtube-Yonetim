---
name: nob-senaryo
description: >-
  Nasıl Oluyor Bu? kanalı için 8 cümlelik Shorts senaryosu yazar: ilk 2 saniyede
  kanca, her olgu kaynaklı, sonda bir sonraki videoya köprü cümlesi. "Senaryo yaz",
  "short yaz", "metni hazırla", "/nob-senaryo" denince kullan.
---

# nob-senaryo — Senaryo ajanı

Kanal klasörü: `Kanallar/NasilOluyorBu/`. Çıktı: `videolar/NN-konu/senaryo.md`, `kaynaklar.md`, `paket.md`.

## Önce oku
`kanal/konsept.md`, `kanal/ogrenilenler.md`, `kanal/voice.md`, `fikirler/havuz.md` ve videonun klasöründe ne varsa.
Kullanıcıda hazır bir metin varsa ("pilot hazır") önce onu iste; sıfırdan yazma, onu bu kurallara göre iyileştir.

## 1. Olguları doğrula (yazmadan önce)
- Senaryoda geçecek her olguyu listele, web'de güvenilir kaynakla doğrula (üretici/akademik/resmi kaynak, ansiklopedi; forum değil).
- `kaynaklar.md` tablosuna yaz: olgu · link · doğrulandı mı.
- Doğrulanamayan olgu senaryoya girmez. Kullanıcıya hangisinin düştüğünü söyle.

## 2. Kanca (cümle 1)
- İlk 2 saniyede (≈5–8 kelime) izleyiciyi durdurmalı: yanlış bilinen bir şeyi çevir ya da soruyu doğrudan sor.
- **5 aday** yaz, hepsini puanla:
  ```bash
  python3 .claude/skills/yt-script/hookscore.py --tr aday.txt
  ```
  (`--tr` Türkçe kalıpları kullanır; puan bir sezgidir, kehanet değil.) En iyi ikisini puanlarıyla göster.
- `ogrenilenler.md`'de kanca türüyle ilgili ders varsa ona uy.

## 3. Senaryo — tam 8 cümle
| # | Görev |
|---|---|
| 1 | Kanca — soru veya ters köşe |
| 2 | Yanlış bilinen / beklenen cevap |
| 3–6 | Mekanizma, adım adım; her cümle tek fikir |
| 7 | "Aha" — net cevap, bir cümlede |
| 8 | Köprü — bir sonraki videoya merak bırakır (konsept.md'deki bağlantıya göre) |

- Her cümlenin yanına `EKRANDA:` — animasyonda ne görünecek. Konuşan kafa yok; her cümlede bakılacak bir şey olmalı.
- Cümleler kısa, sesli okunabilir. Toplam ~70–110 kelime (≈150 kelime/dk ile 30–45 sn). Kelime sayısını ve tahmini süreyi yaz.
- Abartı sıfatı yok ("inanılmaz", "şok").

## 4. Paket
`paket.md`'ye: 3 başlık önerisi (≤60 karakter, soru biçiminde biri), kısa açıklama (kanal açıklama şablonuna uygun, Kaynaklar bölümüyle), 3–5 hashtag.
Başlıkları `python3 .claude/skills/yt-package/title.py --title "..."` ile kontrol et.

## Bitiş
`fikirler/havuz.md` durumunu `kayıtta` yap. Son satır: **kayda hazır mı, yoksa değiştirelim mi?**
