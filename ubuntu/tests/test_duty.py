"""Run the desktop session in a disposable data directory."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class DutyTest(unittest.TestCase):
    def test_student_admin_cycle(self):
        with tempfile.TemporaryDirectory() as home:
            subprocess.run([sys.executable, '-B', '-c',
                            "import runpy; runpy.run_path('tests/test_duty.py')['exercise_session']()"],
                           cwd=Path(__file__).resolve().parents[1],
                           env=dict(os.environ, QT_QPA_PLATFORM='offscreen',
                                    XDG_DATA_HOME=home, HOME=home), check=True, timeout=30)


def exercise_session():
    from datetime import date, timedelta
    from unittest.mock import patch
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QPushButton, QTabWidget, QMessageBox
    from kutuphane.app import (KutuphaneUygulamasi, AuthService, initialize_database,
        KitaplarPenceresi, OgrencilerPenceresi, CatalogService, LoanService, AyarlarPenceresi,
        STUDENT, GirisDialog)
    from kutuphane.ui.ana_panel import MenuButton
    app = QApplication([])
    initialize_database()
    auth = AuthService()
    admin = auth.create_initial_admin("admin", "Test Yönetici", "TestOnly!123")
    program = KutuphaneUygulamasi(app)
    with patch.object(GirisDialog, 'exec', side_effect=AssertionError):
        assert program.baslat()
    panel = program.ana_pencere
    app.processEvents()
    assert panel.session_user == STUDENT
    catalog = CatalogService()
    sid = catalog.create_student(dict(student_number="15", first_name="Ali", last_name="Test",
        class_level="10", branch="A", registration_date=date.today().isoformat()))
    bid = catalog.create_book(dict(book_number="B1", title="Bilim", author="Deneme"))
    service = LoanService()
    lid = service.create_loan(sid, bid, date.today(), date.today()+timedelta(days=7), STUDENT)
    assert service.return_loan(lid, date.today(), STUDENT) == 0

    def check(user, full):
        assert panel.session_user == user
        buttons = {b.item.key:b for b in panel.findChildren(MenuButton)}
        assert buttons["settings"].isEnabled() and buttons["reports"].isEnabled() == full
        for cls, title in [(KitaplarPenceresi,'Yeni Kitap'),(OgrencilerPenceresi,'Yeni Öğrenci')]:
            win = cls(user, catalog)
            win.show()
            app.processEvents()
            visible = [b.text() for b in win.findChildren(QPushButton) if b.isVisible() and b.isEnabled()]
            assert title in visible and "Düzenle" in visible, visible
            assert any("sil" in text.lower() for text in visible) == full, visible
            if not full:
                if cls == KitaplarPenceresi:
                    win.remove_scope('all')
                else:
                    win.delete_all_students()
                    win._bulk_delete(None)
            win.close()
        settings = AyarlarPenceresi(user)
        tabs = settings.findChild(QTabWidget)
        names = [tabs.tabText(i) for i in range(tabs.count())]
        assert names == (['Genel','Kitap Kategorileri','Kullanıcılar','Excel İşlemleri','Yedekleme','Web']
                         if full else ['Kitap Kategorileri','Yedekleme']), names
        if not full:
            settings._restore()
            settings._import('books')
            assert not hasattr(settings, 'users_table')
        settings.close()

    check(STUDENT, False)
    def login(password):
        dialog = app.activeModalWidget()
        dialog.kullanici_adi.setText("admin")
        dialog.parola.setText(password)
        dialog._giris_yap()
        if not dialog.session_user:
            dialog.reject()
    with patch.object(QMessageBox, 'warning'):
        QTimer.singleShot(0, lambda: login("wrong"))
        panel.account.click()
    assert panel.session_user == STUDENT
    QTimer.singleShot(0, lambda: login("TestOnly!123"))
    panel.account.click()
    check(admin, True)
    panel.account.click()
    check(STUDENT, False)
    assert len(catalog.list_students()) == 1
    panel.close()
