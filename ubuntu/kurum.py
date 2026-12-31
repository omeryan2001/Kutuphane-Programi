"""Kullanıcının kurum ayarlarını ve isteğe bağlı görsellerini düzenler."""
import json
import os
import shutil
from pathlib import Path
from PySide6.QtWidgets import (QApplication,QFileDialog,QFormLayout,QLineEdit,
                               QPushButton,QWidget,QMessageBox)
from urllib.parse import urlsplit

root=Path.home()/".config"/"kutuphane-programi"
path=root/"kurum.json"
values=json.loads(path.read_text()) if path.exists() else {}
app=QApplication([])
win=QWidget()
win.setWindowTitle("Kurum ayarları")
form=QFormLayout(win)
fields={}
for k,label in [('program','Program adı'),('kurum','Kurum adı'),('iletisim','Herkese açık iletişim'),('site','Web sitesi kökü')]:
    field=QLineEdit(values.get(k,'Kütüphane Programı' if k=='program' else ''))
    fields[k]=field
    form.addRow(label,field)
images={}
def choose(name,button):
    filename,_=QFileDialog.getOpenFileName(win,'Görsel seç','','PNG (*.png)')
    if filename:
        images[name]=Path(filename)
        button.setText(images[name].name)
for name,label in [('logo.png','Logo seç'),('foto.png','Fotoğraf seç')]:
    button=QPushButton(label)
    button.clicked.connect(lambda checked=False,n=name,b=button:choose(n,b))
    form.addRow(button)
def save():
    fields_now={k:v.text().strip() for k,v in fields.items()}
    try:
        url=fields_now['site'].rstrip('/')
        u=urlsplit(url)
        if url and (not u.hostname or u.username or u.password or u.path or u.query or u.fragment or not (u.scheme=='https' or (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1')))):
            raise ValueError('HTTPS site kökünü girin veya boş bırakın.')
        if url!=values.get('site','').rstrip('/'):
            from kutuphane.services import cloud_catalog
            if cloud_catalog.KEY.exists():
                raise ValueError('Sunucu değişiminden önce Ayarlar → Web üzerinden eski bağlantıyı kaldırın.')
        root.mkdir(mode=0o700,parents=True,exist_ok=True)
        for name,src in images.items():
            if src.resolve()!=(root/name).resolve():shutil.copyfile(src,root/name)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps({**values,**fields_now},ensure_ascii=False,indent=2))
        os.replace(tmp,path)
    except (OSError,ValueError) as e:
        QMessageBox.warning(win,'Kaydedilemedi',str(e))
        return
    QMessageBox.information(win,'Kaydedildi','Değişiklikler için uygulamayı ve varsa web sunucusunu yeniden başlatın.')
    win.close()
button=QPushButton('Kaydet')
button.clicked.connect(save)
form.addRow(button)
win.resize(520,260)
win.show()
app.exec()
