from datetime import timedelta
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import (QDialog,QLabel,QPushButton,QTableWidget,QTableWidgetItem,
    QAbstractItemView,QHBoxLayout,QVBoxLayout,QMessageBox,QHeaderView)
from kutuphane.services import desk,cloud_catalog as cloud
from kutuphane.services.loan_service import LoanService, LoanError
from .journal import audit

class Holds(QDialog):
    def __init__(self,user,parent=None):
        super().__init__(parent)
        self.user=user
        self.setWindowTitle("Rezervasyonlar")
        self.resize(950,510)
        area=QVBoxLayout(self)
        title=QLabel("Teslim bekleyen kitaplar")
        title.setObjectName("pageTitle")
        area.addWidget(title)
        area.addWidget(QLabel("İptal yalnızca teslim bekleyen kitaplar içindir. Teslim edilmiş kitapları Kitap İade ekranından alın."))
        self.table=QTableWidget(0,6)
        self.table.setHorizontalHeaderLabels(["Okul no","Öğrenci","Kitap no","Kitap","Raf","Son teslim zamanı"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch)
        area.addWidget(self.table)
        self.status=QLabel()
        self.status.setWordWrap(True)
        area.addWidget(self.status)
        self.message=QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.PlainText)
        area.addWidget(self.message)
        line=QHBoxLayout()
        area.addLayout(line)
        self.give=QPushButton("Teslim et")
        self.drop=QPushButton("Rezervasyonu iptal et")
        self.give.clicked.connect(lambda:self.act(True))
        self.drop.clicked.connect(lambda:self.act(False))
        for w in (self.give,self.drop):
            w.setAutoDefault(False)
            line.addWidget(w)
        self.returns=QPushButton("Kitap İade ekranını aç")
        self.returns.setAutoDefault(False)
        self.returns.clicked.connect(self.open_returns)
        line.addWidget(self.returns)
        line.addStretch()
        close=QPushButton("Sekmeyi kapat")
        close.clicked.connect(self.accept)
        close.setAutoDefault(False)
        line.addWidget(close)
        self.rows=[]
        self.table.itemSelectionChanged.connect(self.controls)
        self.clock=QTimer(self)
        self.clock.timeout.connect(self.refresh)
        self.finished.connect(self.clock.stop)
        self.clock.start(2000)
        self.refresh()
        if desk.MODE.exists():cloud.changed()
    def open_returns(self):
        panel=self.parent()
        self.accept()
        if panel is not None:
            panel.menu_selected.emit("return")

    def current(self):
        selected=self.table.selectionModel().selectedRows()
        if selected and selected[0].row()<len(self.rows):return self.rows[selected[0].row()]
    def controls(self):
        for w in (self.give,self.drop):w.setEnabled(bool(self.current()))
    def refresh(self):
        self.status.setText((cloud.read(cloud.STATE) or "Bağlantı bekleniyor") if desk.MODE.exists() else "Yeni talepler kapalı. Yönetici → Ayarlar → Web")
        rows=desk.active()
        if rows!=self.rows:
            old=self.current()
            self.rows=rows
            self.table.setRowCount(0)
            self.table.setRowCount(len(rows))
            for i,r in enumerate(rows):
                for j,value in enumerate((r['student_number'],r['first_name']+' '+r['last_name'],r['book_number'],r['title'],r['shelf_number'],r['until_at'])):
                    self.table.setItem(i,j,QTableWidgetItem(str(value or '—')))
                if old and old['id']==r['id']:self.table.selectRow(i)
        self.controls()
    def act(self,give):
        r=self.current()
        if not r:return
        msg=f"{r['student_number']} · {r['first_name']} {r['last_name']}\n{r['book_number']} · {r['title']} · Raf {r['shelf_number']}"
        service=LoanService()
        today=desk.datetime.now(desk.ZONE).date()
        due=today+timedelta(days=service.default_loan_days())
        msg+=f"\nSon iade tarihi {due:%d.%m.%Y}\nKitap teslim edilsin mi?" if give else "\nYalnızca bu rezervasyon iptal edilsin mi? Açık ödünçler korunur."
        if QMessageBox.question(self,"Rezervasyon",msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        try:
            if give:
                service.create_loan(r['student'],r['book'],today,due,self.user,hold_id=r['id'])
                text="Kitap teslim edildi. Kitap İade listesine eklendi."
            else:
                if not desk.cancel(r['id']):raise LoanError("Kayıt değişti.")
                text="Rezervasyon iptal edildi."
            audit(self.user,text)
            from kutuphane.database import database_connection
            with database_connection() as db:
                free,held,borrowed=desk.balance(db,r["book"])
            self.message.setText(f"{text}  Kitap no {r['book_number']}  ·  Rafta {free}  ·  Rezerve {held}  ·  Ödünçte {borrowed}")
            if hasattr(self.parent(),"hold_status"):self.parent().hold_status.request(True)
        except LoanError as e:QMessageBox.warning(self,"Rezervasyon",str(e))
        self.refresh()
