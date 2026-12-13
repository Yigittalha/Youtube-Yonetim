"""Referans video analizi — sadece YAPI bilgisi (süre, kesme sıklığı, ilk 3 sn, yazı yoğunluğu tahmini).

Videodan kare, ses ya da metin SAKLANMAZ; çıktı yalnızca sayılardan oluşur.
"""
import datetime as dt, glob, json, os, re, shutil, subprocess, sys
from pathlib import Path


def ffbin(name):
    f = shutil.which(name)
    if f:
        return f
    hits = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""),
                                  "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin", name + ".exe"))
    if hits:
        return hits[0]
    raise RuntimeError(f"{name} bulunamadı (ffmpeg kurulu olmalı)")


def _calistir(args):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")


def analiz_et(path: Path, esik=0.3):
    probe = json.loads(_calistir([ffbin("ffprobe"), "-v", "error", "-print_format", "json",
                                  "-show_format", "-show_streams", str(path)]).stdout or "{}")
    sure = float(probe.get("format", {}).get("duration", 0) or 0)
    vs = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), {})
    ses = any(s.get("codec_type") == "audio" for s in probe.get("streams", []))
    w, h = vs.get("width"), vs.get("height")

    # 1) kesmeler: sahne değişimi skoru eşiği aşan kareler
    out = _calistir([ffbin("ffmpeg"), "-hide_banner", "-i", str(path), "-an", "-vf",
                     f"select='gt(scene,{esik})',showinfo", "-f", "null", "-"]).stderr
    kesmeler = sorted(float(x) for x in re.findall(r"pts_time:([\d.]+)", out))

    # 2) yazı/grafik yoğunluğu tahmini: kenar yoğunluğu (OCR değil, yaklaşık)
    out = _calistir([ffbin("ffmpeg"), "-hide_banner", "-i", str(path), "-an", "-vf",
                     "fps=2,scale=270:-2,edgedetect=low=0.2:high=0.5,signalstats,"
                     "metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"]).stderr
    zaman = [float(x) for x in re.findall(r"pts_time:([\d.]+)", out)]
    kenar = [float(x) for x in re.findall(r"lavfi\.signalstats\.YAVG=([\d.]+)", out)]
    eslesme = list(zip(zaman, kenar)) if len(zaman) == len(kenar) else [(i / 2, k) for i, k in enumerate(kenar)]
    ort = lambda xs: round(sum(xs) / len(xs), 2) if xs else None  # noqa: E731
    ilk3 = [k for t, k in eslesme if t < 3]

    n = len(kesmeler)
    return {
        "dosya": path.name,
        "olusturma": dt.datetime.now().isoformat(timespec="seconds"),
        "sure_sn": round(sure, 2),
        "cozunurluk": f"{w}x{h}" if w else None,
        "dikey": bool(w and h and h > w),
        "ses_var": ses,
        "kesme_sayisi": n,
        "ortalama_plan_suresi_sn": round(sure / (n + 1), 2) if sure else None,
        "dakikada_kesme": round(n / sure * 60, 1) if sure else None,
        "ilk_3sn": {
            "kesme_sayisi": sum(1 for t in kesmeler if t < 3),
            "ilk_kesme_sn": round(kesmeler[0], 2) if kesmeler else None,
            "kenar_yogunlugu": ort(ilk3),
        },
        "yazi_yogunlugu_tahmini": ort(kenar),
        "not": ("Kesme: ffmpeg sahne skoru > %.2f. Yazı yoğunluğu OCR değil, kenar yoğunluğuna dayalı "
                "yaklaşık değerdir (yüksek = daha çok yazı/çizgi/grafik). Videodan içerik saklanmadı." % esik),
    }


if __name__ == "__main__":
    print(json.dumps(analiz_et(Path(sys.argv[1])), ensure_ascii=False, indent=1))
