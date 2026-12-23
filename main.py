"""Kütüphane Programı uygulamasinin giris noktasi."""

import os
import sys

from kutuphane.config import kullanici_veri_klasoru, kaynak_yolu

# Matplotlib'in macOS uygulama paketinde salt okunur bir klasore yazmaya
# calismasini engeller. Grafik onbellegi kullanicinin veri klasorunde tutulur.
os.environ.setdefault(
    "MPLCONFIGDIR",
    str(kullanici_veri_klasoru() / "matplotlib"),
)

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from kutuphane.app import KutuphaneUygulamasi


def main() -> int:
    """Qt uygulamasini olusturur ve olay dongusunu baslatir."""
    qt_uygulamasi = QApplication(sys.argv)
    qt_uygulamasi.setDesktopFileName("kutuphane-programi")
    qt_uygulamasi.setApplicationName("Kütüphane Programı")
    qt_uygulamasi.setOrganizationName("Kütüphane Programı")
    qt_uygulamasi.setWindowIcon(QIcon.fromTheme("accessories-dictionary"))

    uygulama = KutuphaneUygulamasi(qt_uygulamasi)
    if not uygulama.baslat():
        return 0

    return qt_uygulamasi.exec()


if __name__ == "__main__":
    raise SystemExit(main())
