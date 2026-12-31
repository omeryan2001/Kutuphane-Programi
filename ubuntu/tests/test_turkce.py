import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox
from kutuphane.ui.turkce import kur
from kutuphane.config import kaynak_yolu


class Turkce(unittest.TestCase):
    def test_onay(self):
        app=QApplication.instance() or QApplication([])
        kur(app)
        buttons=QMessageBox.StandardButton
        dialog=QMessageBox()
        dialog.setStandardButtons(buttons.Yes|buttons.No|buttons.Ok|buttons.Cancel|buttons.Save)
        self.assertEqual({b.text().replace("&","") for b in dialog.buttons()},
                         {"Evet","Hayır","Tamam","İptal","Kaydet"})

    def test_baslatici(self):
        desktop=kaynak_yolu("kutuphane-programi.desktop").read_text()
        self.assertIn("Name=Kütüphane Programı\n", desktop)
