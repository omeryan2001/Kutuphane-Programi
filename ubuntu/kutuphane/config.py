from kutuphane import brand
"""Uygulama genelinde kullanilan yol ve sabitler."""

import os
import platform
import sys
from pathlib import Path


UYGULAMA_ADI = brand.NAME
UYGULAMA_KLASOR_ADI = "KutuphaneProgramiOSS"
VERITABANI_DOSYA_ADI = "kutuphane.db"


def kaynak_yolu(relative_path: str) -> Path:
    """Kaynak dosyasini gelistirme ve paketlenmis uygulamada bulur."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / relative_path
    return Path(__file__).resolve().parent.parent / relative_path


def kullanici_veri_klasoru() -> Path:
    """Isletim sistemine uygun, yazilabilir veri klasorunu dondurur."""
    sistem = platform.system()

    if sistem == "Windows":
        temel_klasor = Path(
            os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")
        )
    elif sistem == "Darwin":
        temel_klasor = Path.home() / "Library" / "Application Support"
    else:
        temel_klasor = Path(
            os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
        )

    return temel_klasor / UYGULAMA_KLASOR_ADI


VERI_KLASORU = kullanici_veri_klasoru()
VERITABANI_YOLU = VERI_KLASORU / VERITABANI_DOSYA_ADI
YEDEK_KLASORU = VERI_KLASORU / "yedekler"
DISA_AKTARMA_KLASORU = VERI_KLASORU / "disari_aktarilanlar"
