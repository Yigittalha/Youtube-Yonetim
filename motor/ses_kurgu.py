"""Ses kurgusu: anlatımı görsel vuruşlara göre yeniden zamanlar, efekt + fon ekler, YouTube seviyesine getirir.

Kullanım:
  python motor/ses_kurgu.py <gorev.json> <anlatim.mp3>
Okuduğu (gorev.json):
  segmentler_ham (yoksa segmentler) — anlatımdaki konuşma parçaları [baş, son, metin]
  ses_kurgu.ek_sessizlik — {"parça no": saniye}: o parçadan sonra eklenecek sessizlik
  ses_kurgu.son_bekleme  — en sona eklenecek sessizlik (son kart okunabilsin)
  ses_kurgu.fon_db, ses_kurgu.efekt_db — fon müziği ve efektlerin genel seviyesi
Yazdığı:
  <video>/ses_kurgu.wav, <video>/sureler.json, gorev.json → segmentler (yeni zamanlar), segmentler_ham (ilk hali)
Efektler ve fon ffmpeg ile sentezlenir (hazır ses dosyası yok → telif sorunu yok).
Sonra: python motor/make_video.py <out.mp4> --task <gorev.json> --durations <sureler.json> --audio <ses_kurgu.wav>
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import make_video as mvid  # noqa: E402

SR = 44100


def ff(args):
    subprocess.run([mvid.ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", *args], check=True)


def sure(p):
    out = subprocess.run([mvid.ffmpeg_bin(), "-hide_banner", "-i", str(p)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stderr
    import re
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def cumle_sonlari(segs, cumleler):
    """Her cümlenin son parçasının indeksi (kelime sayısıyla eşleştirilir)."""
    out, i = [], 0
    for c in cumleler:
        need, got = len(c.split()), 0
        while got < need and i < len(segs):
            got += len(segs[i][2].split())
            i += 1
        out.append(i - 1)
    return out


EFEKT = {  # tür → (lavfi kaynağı, süre)
    "whoosh": ("anoisesrc=color=pink:d=0.45:a=0.9,bandpass=f=1800:w=2600,afade=t=in:d=0.18,afade=t=out:st=0.2:d=0.25", 0.45),
    "yirtik": ("anoisesrc=color=white:d=0.7:a=0.8,highpass=f=900,lowpass=f=6000,tremolo=f=28:d=0.8,"
               "afade=t=in:d=0.05,afade=t=out:st=0.35:d=0.35", 0.7),
    "vurus": ("aevalsrc='0.9*sin(2*PI*(48+40*exp(-12*t))*t)*exp(-4*t)+0.25*(random(0)-0.5)*exp(-30*t)':d=0.9", 0.9),
    "pop": ("aevalsrc='0.6*sin(2*PI*(520+500*t)*t)*exp(-18*t)':d=0.25", 0.25),
    "ding": ("aevalsrc='0.5*sin(2*PI*1318*t)*exp(-4*t)+0.25*sin(2*PI*1976*t)*exp(-5*t)':d=1.0", 1.0),
    "alarm": ("aevalsrc='0.45*sin(2*PI*740*t)*lt(mod(t,0.28),0.14)*exp(-1.2*t)':d=0.85", 0.85),
}


def efekt_kaynagi(tur, d=None):
    if tur == "su":
        d = d or 2.5
        return (f"anoisesrc=color=brown:d={d}:a=0.9,lowpass=f=1100,highpass=f=120,tremolo=f=7:d=0.5,"
                f"afade=t=in:d=0.3,afade=t=out:st={d - 0.5}:d=0.5", d)
    return EFEKT[tur]


def main():
    gorev_p, anlatim = Path(sys.argv[1]), Path(sys.argv[2])
    vdir = gorev_p.parent
    cfg = json.loads(gorev_p.read_text(encoding="utf-8"))
    sk = cfg.get("ses_kurgu", {})
    segs = cfg.get("segmentler_ham") or cfg["segmentler"]
    ek = {int(k): float(v) for k, v in sk.get("ek_sessizlik", {}).items()}
    son_bekleme = float(sk.get("son_bekleme", 1.2))
    T = sure(anlatim)
    n = len(segs)

    # 1) parçalara böl, aralara sessizlik ekle
    kes = [(segs[i][1] + segs[i + 1][0]) / 2 for i in range(n - 1)]
    sinir = [0.0] + kes + [T]
    flt, etiket = [], []
    for i in range(n):
        flt.append(f"[0:a]atrim=start={sinir[i]:.3f}:end={sinir[i + 1]:.3f},asetpts=PTS-STARTPTS,"
                   f"aformat=sample_rates={SR}:channel_layouts=mono[p{i}]")
        etiket.append(f"[p{i}]")
        d = ek.get(i, 0.0) + (son_bekleme if i == n - 1 else 0.0)
        if d > 0:
            flt.append(f"aevalsrc=0:d={d:.3f}:s={SR},aformat=channel_layouts=mono[s{i}]")
            etiket.append(f"[s{i}]")
    flt.append("".join(etiket) + f"concat=n={len(etiket)}:v=0:a=1[out]")
    yeniden = vdir / "_anlatim_zamanli.wav"
    ff(["-i", str(anlatim), "-filter_complex", ";".join(flt), "-map", "[out]", str(yeniden)])

    # 2) yeni zamanlar
    kay = [sum(ek.get(j, 0.0) for j in range(i)) for i in range(n)]
    yeni = [[round(a + kay[i], 3), round(b + kay[i], 3), s] for i, (a, b, s) in enumerate(segs)]
    toplam = T + sum(ek.values()) + son_bekleme
    sonlar = cumle_sonlari(segs, cfg["sentences"])
    sinirlar = [0.0] + [(yeni[L][1] + ek.get(L, 0.0) / 2 + yeni[L + 1][0]) / 2 if L + 1 < n else toplam
                        for L in sonlar[:-1]]
    sureler = [round(b - a, 3) for a, b in zip(sinirlar, sinirlar[1:] + [toplam])]
    cfg.setdefault("segmentler_ham", segs)
    cfg["segmentler"] = yeni
    cfg["min_dur"] = sureler
    gorev_p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    (vdir / "sureler.json").write_text(json.dumps(sureler), encoding="utf-8")

    # 3) efekt zamanları sahneden
    mvid.apply_task(cfg)
    tl = mvid.Timeline(sureler)
    sahne = mvid.sahne_modulu(cfg["scene"])
    sahne.mv = mvid
    cues = sahne.efektler(tl) if hasattr(sahne, "efektler") else []
    efekt_db = float(sk.get("efekt_db", 0))
    fon_db = float(sk.get("fon_db", -30))
    L = tl.total + 0.2

    # 4) karıştır: anlatım (EQ + kompresör) + efektler + fon (anlatım konuşurken kısılır) → -14 LUFS
    girdiler = ["-i", str(yeniden)]
    flt = ["[0:a]highpass=f=80,equalizer=f=3200:t=q:w=1.2:g=2.5,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,"
           f"apad=whole_dur={L:.3f},asplit=2[ses][yan]"]
    mixler = ["[ses]"]
    for k, c in enumerate(cues):
        src, d = efekt_kaynagi(c[1], c[3] if len(c) > 3 else None)
        girdiler += ["-f", "lavfi", "-t", f"{d:.3f}", "-i", src + f",aresample={SR}"]
    # girdi sırası: 0 anlatım, 1..len(cues) efektler, son fon
    for k, c in enumerate(cues):
        zaman, db = c[0], c[2] + efekt_db
        ms = max(0, int(zaman * 1000))
        flt.append(f"[{k + 1}:a]aformat=channel_layouts=mono,volume={db}dB,adelay={ms}:all=1,apad=whole_dur={L:.3f}[e{k}]")
        mixler.append(f"[e{k}]")
    fon_i = len(cues) + 1
    fon = ("aevalsrc='(0.30*sin(2*PI*110*t)+0.22*sin(2*PI*164.81*t)+0.18*sin(2*PI*220.5*t)+0.12*sin(2*PI*261.63*t))"
           f"*(0.75+0.25*sin(2*PI*0.15*t))':d={L:.3f}:s={SR}")
    girdiler += ["-f", "lavfi", "-i", fon]
    flt.append(f"[{fon_i}:a]lowpass=f=900,afade=t=in:d=1.5,afade=t=out:st={max(0, L - 1.5):.3f}:d=1.5,"
               f"volume={fon_db}dB[fon0]")
    flt.append("[fon0][yan]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[fon]")
    mixler.append("[fon]")
    flt.append("".join(mixler) + f"amix=inputs={len(mixler)}:duration=longest:normalize=0,"
               "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[mix]")
    cikti = vdir / "ses_kurgu.wav"
    ff([*girdiler, "-filter_complex", ";".join(flt), "-map", "[mix]", "-t", f"{L:.3f}", str(cikti)])
    print(json.dumps({"anlatim_sn": round(T, 2), "eklenen_sn": round(sum(ek.values()) + son_bekleme, 2),
                      "toplam_sn": round(L, 2), "sureler": sureler, "efekt": len(cues), "cikti": str(cikti)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
