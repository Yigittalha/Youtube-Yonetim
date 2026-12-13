# YouTube Yönetim Üssü

Bu klasör birden fazla YouTube kanalını yönettiğimiz merkez. Kullanıcıyla Türkçe konuş.

## Yapı
```
Kanallar/
├── _sablon/                ← yeni kanal açarken kopyalanır, içine iş kaydetme
└── <KanalAdi>/
    ├── CLAUDE.md           ← kanalın linki, ID'si, döngüsü, kesin kuralları
    ├── kanal/              ← konsept.md, ogrenilenler.md, voice.md
    ├── fikirler/havuz.md
    ├── videolar/NN-konu/   ← senaryo.md, kaynaklar.md, paket.md, medya
    └── analiz/             ← veriler/, raporlar/
```

## Kanallar
- **NasilOluyorBu** — Nasıl Oluyor Bu? (@nasiloluyorbu_tr), Türkçe, Shorts ağırlıklı. Komutlar: `/nob-fikir`, `/nob-senaryo`, `/nob-analiz`.

## Çalışma kuralları
- Her iş bir kanal içindir. Kullanıcı kanalı belirtmezse ve birden fazla kanal varsa sor; tek kanal varsa onu kullan.
- İşe başlamadan önce kanalın `CLAUDE.md`, `kanal/konsept.md`, `kanal/ogrenilenler.md` ve `kanal/voice.md` dosyalarını oku. İçeriği kanalın dilinde yaz.
- Üretilen her şeyi kanalın klasörüne kaydet (video işleri `videolar/NN-konu/` altına).
- Yeni kanal: `Kanallar/_sablon` klasörünü `Kanallar/<KanalAdi>` olarak kopyala, CLAUDE.md ve konsept.md'yi doldur.
- Genel `yt-*` skill'leri `.claude/skills/` içinde. Python araçları `python3` ile çalışır.
- YouTube Studio'ya Chrome üzerinden hy356210@gmail.com hesabıyla erişilir; kanallarda Yönetici rolü var. Herkese açık veya kalıcı değişiklikten önce kullanıcıya sor.
- Hiçbir video otomatik yüklenmez/yayınlanmaz.
- Rakam, sonuç veya kaynak uydurma.
