"""İsteğe bağlı: resmi YouTube Data API ile tek video yükleme + yüklenmiş videoların durumunu okuma
(yetkiler: youtube.upload ve youtube.readonly — silme/düzenleme yetkisi yok).

- client_secret.json ve token.json bu klasörde (panel/) durur, .gitignore'dadır.
- Video HER ZAMAN 'private' yüklenir, Made for Kids = hayır. Yayına alma kullanıcıda.
- Toplu/kendiliğinden yükleme yok: panel her seferinde tek video, onay penceresinden sonra çağırır.
Kurulum: README.md → "Otomatik yükleme (isteğe bağlı)".
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECRET = HERE / "client_secret.json"
TOKEN = HERE / "token.json"  # eski tek-kanal token (varsa ilk kanal kullanır)


def _token(kanal):
    """Her kanalın izni ayrı: token_<kanal>.json (Google izin ekranında o kanalın hesabı/kanalı seçilir)."""
    return HERE / f"token_{kanal}.json" if kanal else TOKEN
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]


def durum(kanal=None):
    try:
        import googleapiclient.discovery  # noqa: F401
        import google_auth_oauthlib.flow  # noqa: F401
    except ImportError:
        return {"hazir": False, "neden": "Google kütüphaneleri kurulu değil "
                "(pip install google-api-python-client google-auth-oauthlib). README'ye bakın."}
    if not SECRET.exists():
        return {"hazir": False, "neden": "panel/client_secret.json yok. README → Otomatik yükleme kurulumu."}
    return {"hazir": True, "neden": "", "yetkili": _token(kanal).exists()}


def _kimlik(kanal=None):
    tok = _token(kanal)
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds = Credentials.from_authorized_user_file(str(tok), SCOPES) if tok.exists() else None
    if creds and not creds.has_scopes(SCOPES):  # eski token yalnız yükleme yetkili: bir kez yeniden izin istenir
        creds = None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        # İlk seferde tarayıcıda Google'ın kendi izin ekranı açılır; kullanıcı onaylar.
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES).run_local_server(
            host="127.0.0.1", port=0, open_browser=True)
    tok.write_text(creds.to_json(), encoding="utf-8")
    return creds


def yukle(dosya: Path, baslik: str, aciklama: str, etiketler: list, kanal=None) -> str:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    yt = build("youtube", "v3", credentials=_kimlik(kanal))
    body = {
        "snippet": {"title": baslik[:100], "description": aciklama[:5000], "tags": etiketler,
                    "categoryId": "28", "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(dosya), chunksize=8 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]


def durumlar(video_idler: list, kanal=None) -> dict:
    """Video başına: görünürlük (private/unlisted/public), yayın zamanı (yerel saat, 'YYYY-MM-DD HH:MM'), görüntülenme."""
    import datetime as dt
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=_kimlik(kanal))
    out = {}
    for i in range(0, len(video_idler), 50):
        r = yt.videos().list(part="status,snippet,statistics", id=",".join(video_idler[i:i + 50])).execute()
        for it in r.get("items", []):
            st = it["status"]
            zaman = st.get("publishAt") if st.get("privacyStatus") != "public" else it["snippet"].get("publishedAt")
            yerel = dt.datetime.fromisoformat(zaman.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M") if zaman else None
            out[it["id"]] = {"gorunurluk": st.get("privacyStatus"), "planli": bool(st.get("publishAt")),
                             "yayin": yerel, "baslik": it["snippet"].get("title"),
                             "goruntulenme": int(it.get("statistics", {}).get("viewCount", 0))}
    return out
