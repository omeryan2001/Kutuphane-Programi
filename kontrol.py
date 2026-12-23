import os, sys, tempfile
from pathlib import Path
from datetime import date, timedelta
tmp = tempfile.TemporaryDirectory()
os.environ.update(QT_QPA_PLATFORM="offscreen", XDG_DATA_HOME=tmp.name, QT_API="pyside6")
sys.path.insert(0, str(Path(sys.argv[1]).resolve()) if len(sys.argv)>1 else str(Path(__file__).parent))
sys.path.append(str(Path(__file__).parent/"tests"))
import main
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
from test_student_deletion_privacy import book_data, student_data
from kutuphane.services import CatalogService, LoanService
from kutuphane.services.data_transfer_service import DataTransferService
from kutuphane.config import VERITABANI_YOLU
assert Path(tmp.name) in VERITABANI_YOLU.parents
app=QApplication([])
ui=main.KutuphaneUygulamasi(app)
QMessageBox.information=lambda *a: None
def login():
    w=app.activeModalWidget()
    w.kullanici_adi.setText('testadmin')
    w.parola.setText('TestOnly!123')
    w._giris_yap()
def setup():
    w=app.activeModalWidget()
    w.ad_soyad.setText('Test Yönetici')
    w.kullanici_adi.setText('testadmin')
    w.parola.setText('TestOnly!123')
    w.parola_tekrar.setText('TestOnly!123')
    w._hesap_olustur()
    QTimer.singleShot(20,login)
QTimer.singleShot(10,setup)
assert ui.baslat()
user=ui.ana_pencere.session_user
c=CatalogService()
s=c.create_student(student_data())
b=c.create_book(dict(book_data(), title="Çığ ve Işık"))
l=LoanService()
t=date.today()
i=l.create_loan(s,b,t,t+timedelta(days=10),user)
assert c.get_book(b)['available_quantity']==0
d=DataTransferService()
backup=d.backup_database(Path(tmp.name)/'test.db')
l.return_loan(i,t,user)
assert c.get_book(b)['available_quantity']==1
assert d.restore_database(backup).exists()
assert len(l.list_active_loans())==1
for key in ['books','students','loan','return','overdue','search','reports','settings','ai_assistant']:
    QTimer.singleShot(80,lambda:app.activeModalWidget().reject())
    ui._menu_secildi(key)
    print(key,flush=True)
from openpyxl import load_workbook
out=d.export_books(Path(tmp.name)/'kitap.xlsx')
assert 'Çığ ve Işık' in next(load_workbook(out).active.iter_rows(min_row=2,values_only=True))
print('OK',flush=True)
from unittest.mock import patch
from kutuphane.ui.ayarlar_penceresi import AyarlarPenceresi
from kutuphane.services.backups import Backups,DataTransferError
from PySide6.QtWidgets import QFileDialog
w=AyarlarPenceresi(user)
folder=Backups().folder
assert list(folder.glob("kutuphane_gunluk*.db"))
with patch.object(QFileDialog,"getOpenFileName",return_value=(str(out),"")):
    w._import("books")
    assert list(folder.glob("kutuphane_kitap*.db"))
    with patch.object(Backups,"save",side_effect=DataTransferError("test")),patch.object(QMessageBox,"warning"),patch.object(w.transfer,"import_students") as imp:
        w._import("students")
        imp.assert_not_called()
QTimer.singleShot(80,ui.ana_pencere.close)
app.exec()
assert list(folder.glob("kutuphane_kapanis*.db"))
print("Yedekleme ve kapanış başarılı.")
