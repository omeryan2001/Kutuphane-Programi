"""Kurum ayarları kaynak dizininin dışında tutulur."""
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path.home()/".config"/"kutuphane-programi"
FILE = ROOT/"kurum.json"
settings = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
NAME = settings.get("program") or "Kütüphane Programı"
SCHOOL = settings.get("kurum", "")
CONTACT = settings.get("iletisim", "")
LOGO = ROOT/"logo.png"
PHOTO = ROOT/"foto.png"
SITE = settings.get("site", "").strip().rstrip("/")
if SITE:
    u = urlsplit(SITE)
    if not u.hostname or u.username or u.password or u.path or u.query or u.fragment or not (
        u.scheme == "https" or (u.scheme == "http" and u.hostname in ("127.0.0.1","localhost"))
    ):
        raise ValueError("Geçerli bir HTTPS site kökü girin.")
