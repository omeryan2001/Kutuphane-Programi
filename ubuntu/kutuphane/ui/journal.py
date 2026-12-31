"""On-device action history. No student, password, token or document contents."""
import sqlite3
from contextlib import closing
from datetime import datetime
from time import time
from PySide6.QtCore import QEvent, QObject, QTimer, Qt
from PySide6.QtWidgets import (QApplication,QDialog,QLabel,QPushButton,QTableWidget,
    QTableWidgetItem,QVBoxLayout,QAbstractItemView,QHBoxLayout,QMessageBox)
from kutuphane.config import VERITABANI_YOLU
from kutuphane.models.user import STUDENT

PATH=VERITABANI_YOLU.parent/"islem-gunlugu.sqlite3"

def connect():
    PATH.parent.mkdir(parents=True,exist_ok=True)
    if not PATH.exists():PATH.touch(exist_ok=True,mode=0o600)
    db=sqlite3.connect(PATH,timeout=2)
    db.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, stamp TEXT, actor TEXT, event TEXT)")
    return db

def audit(user,event):
    actor=getattr(user,"username","") or "Görevli öğrenci"
    try:
        with closing(connect()) as db, db:
            db.execute("INSERT INTO events(stamp,actor,event) VALUES (?,?,?)",
                       (datetime.now().isoformat(" ",timespec="seconds"),actor,event))
    except (OSError,sqlite3.Error):
        QMessageBox.warning(None,"İşlem günlüğü","Günlük yazılamadı. Disk alanını ve izinleri kontrol edin.")

def history(parent):
    if parent.user.role!="admin":return
    w=QDialog(parent)
    w.setWindowTitle("Bu cihazdaki işlem günlüğü")
    w.resize(790,470)
    box=QVBoxLayout(w)
    box.addWidget(QLabel("En yeni işlemler üstte · Cihaz saati · Sayfa başına 100 kayıt"))
    table=QTableWidget(0,3)
    table.setHorizontalHeaderLabels(["Zaman","Hesap","İşlem"])
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    box.addWidget(table)
    bar=QHBoxLayout()
    box.addLayout(bar)
    prev,nxt,close=[QPushButton(x) for x in ("Daha yeni","Daha eski","Kapat")]
    for b in (prev,nxt,close):bar.addWidget(b)
    page=0
    def load(i):
        nonlocal page
        page=max(0,i)
        try:
            with closing(connect()) as db:
                rows=db.execute("SELECT stamp,actor,event FROM events ORDER BY id DESC LIMIT 101 OFFSET ?",(100*page,)).fetchall()
        except (OSError,sqlite3.Error):
            QMessageBox.warning(w,"Günlük","İşlem günlüğü okunamadı.")
            return
        table.setRowCount(min(100,len(rows)))
        for n,row in enumerate(rows[:100]):
            for col,x in enumerate(row):table.setItem(n,col,QTableWidgetItem(x))
        table.resizeColumnsToContents()
        table.horizontalHeader().setStretchLastSection(True)
        prev.setEnabled(page>0)
        nxt.setEnabled(len(rows)>100)
    prev.clicked.connect(lambda:load(page-1))
    nxt.clicked.connect(lambda:load(page+1))
    close.clicked.connect(w.accept)
    load(0)
    w.exec()
    w.deleteLater()

class IdleGuard(QObject):
    events={QEvent.KeyPress,QEvent.MouseButtonPress,QEvent.MouseButtonDblClick,
            QEvent.Wheel,QEvent.TouchBegin,QEvent.TouchUpdate,QEvent.TabletPress}
    def __init__(self,panel):
        super().__init__(panel)
        self.panel=panel
        self.last=time()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(1000)
        QApplication.instance().installEventFilter(self)

    def check(self):
        user=self.panel.session_user
        if user.role!="admin" or 0<=time()-self.last<300:return False
        self.panel.change_session(STUDENT)
        for w in QApplication.topLevelWidgets():
            if w.isVisible() and isinstance(w,QDialog):
                w.reject()
        audit(user,"5 dakika hareketsizlik · Oturum kilitlendi")
        self.panel.statusBar().showMessage("Yönetici oturumu kilitlendi. Öğrenci modundasınız.",12000)
        return True

    def eventFilter(self,obj,event):
        if event.type() in self.events and self.panel.session_user.role=="admin":
            if self.check():return True
            self.last=time()
        return False
