"""Uygulama dilini işletim sisteminin dilinden bağımsız ayarla."""
import sqlite3
from PySide6.QtCore import QLocale, QTranslator
from kutuphane.config import kaynak_yolu


def kur(app):
    QLocale.setDefault(QLocale("tr_TR"))
    if hasattr(app, "_turkce"):
        return
    translator = QTranslator(app)
    if not translator.load(str(kaynak_yolu("assets/translations/qtbase_tr.qm"))):
        from PySide6.QtCore import QLibraryInfo
        if not translator.load("qtbase_tr", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)) and not translator.load("/usr/share/qt6/translations/qtbase_tr.qm"):
            return
    app.installTranslator(translator)
    app._turkce = translator


def hata(exc):
    if isinstance(exc, sqlite3.Error):
        if "locked" in str(exc) or "busy" in str(exc):
            return "Veritabanı başka bir işlemde kullanılıyor. Biraz bekleyip tekrar deneyin."
        if "readonly" in str(exc):
            return "Veritabanına yazılamıyor. Dosya izinlerini kontrol edin."
        if "full" in str(exc):
            return "Diskte yeterli boş alan yok."
        return "Veritabanı işlemi tamamlanamadı. Dosyaya erişimi ve boş disk alanını kontrol edin."
    if isinstance(exc, OSError):
        return "Dosyaya erişilemedi. Klasör izinlerini ve boş disk alanını kontrol edin."
    return str(exc)
