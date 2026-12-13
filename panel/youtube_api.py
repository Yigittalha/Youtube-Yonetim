"""İsteğe bağlı: resmi YouTube Data API ile tek video yükleme (sadece youtube.upload yetkisi).

- client_secret.json ve token.json bu klasörde (panel/) durur, .gitignore'dadır.
- Video HER ZAMAN 'private' yüklenir, Made for Kids = hayır. Yayına alma kullanıcıda.
- Toplu/kendiliğinden yükleme yok: panel her seferinde tek video, onay penceresinden sonra çağırır.
Kurulum: README.md → "Otomatik yükleme (isteğe bağlı)".
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECRET = HERE / "client_secret.json"
TOKEN = HERE / "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def durum():
    try:
        import googleapiclient.discovery  # noqa: F401
        import google_auth_oauthlib.flow  # noqa: F401
    except ImportError:
        return {"hazir": False, "neden": "Google kütüphaneleri kurulu değil "
                "(pip install google-api-python-client google-auth-oauthlib). README'ye bakın."}
    if not SECRET.exists():
        return {"hazir": False, "neden": "panel/client_secret.json yok. README → Otomatik yükleme kurulumu."}
    return {"hazir": True, "neden": "", "yetkili": TOKEN.exists()}


def _kimlik():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        # İlk seferde tarayıcıda Google'ın kendi izin ekranı açılır; kullanıcı onaylar.
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES).run_local_server(
            host="127.0.0.1", port=0, open_browser=True)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


def yukle(dosya: Path, baslik: str, aciklama: str, etiketler: list) -> str:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    yt = build("youtube", "v3", credentials=_kimlik())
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
