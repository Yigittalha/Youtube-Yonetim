import json
p = 'kancalar.json'
old = json.load(open(p, encoding='utf-8'))
json.dump(old, open('kancalar_onceki.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
new = {
    "olusturma": "2026-12-13",
    "kaynak": "Claude · senaryo.md + hookscore.py --tr (kanca_adaylari.txt)",
    "adaylar": [
        {"metin": "Asansörün ipi kopsa bile düşmezsin. Neden?", "puan": 58, "formul": "İmkânsız İddia + Doğrudan Soru", "not": "MEVCUT kayıttaki kanca. WORKABLE; en zayıf boyut somutluk (40). Yeniden kayıt gerekmez."},
        {"metin": "Asansörün ipi kopsa, seni ne durdurur?", "puan": 55, "formul": "Doğrudan Soru", "not": "Saf soru; 7. cümledeki 'seni durduran ... fren' cevabına birebir bağlanır. Somutluk 34."},
        {"metin": "Asansörde ipe güveniyorsan, yanlış yere bakıyorsun.", "puan": 43, "formul": "Hata (Yanlış Bilinen)", "not": "WEAK; merak 24, cevabın yönünü fazla ele veriyor."},
        {"metin": "Seni asansörde tutan şey ip değil.", "puan": 41, "formul": "Yanlış Bilinen / Ters Köşe (saf iddia)", "not": "WEAK ama soru-iddia hipotezi için tek saf iddia adayı. Bedel/tehlike 22."},
        {"metin": "1854'te bir adam asansörünün ipini kestirdi.", "puan": 39, "formul": "Köken (The Origin)", "not": "Olgu kaynaklı (Guinness, ASME) ama formül eşleşmedi; Otis videosunun kancası olarak daha uygun."}
    ],
    "onerilen": 0,
    "analiz": old.get("analiz")
}
json.dump(new, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('ok', new['onerilen'])
