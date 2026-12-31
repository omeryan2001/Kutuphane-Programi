from kutuphane import brand
import json
from kutuphane.services import local_transition as transition
from PySide6.QtCore import QUrl,Qt
from PySide6.QtNetwork import QNetworkAccessManager,QNetworkRequest
import re
from .journal import audit
from kutuphane.services import desk
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QWidget, QLabel, QLineEdit, QPushButton, QVBoxLayout, QMessageBox
from kutuphane.services import cloud_catalog as cloud


class WebPanel(QWidget):
    def __init__(self,user=None):
        super().__init__()
        self.user=user
        layout = QVBoxLayout(self)
        intro = QLabel("Kütüphane kataloğunu web sitesinde yayımla")
        intro.setObjectName("pageTitle")
        layout.addWidget(intro)
        help_text = QLabel("Ödünç ve iade işlemleri Ubuntu’da kaydedilir. Otomatik kontrol açıkken ödünç ve iadeler beklemeden gönderilir. Rezervasyon açılırsa yalnızca okul numaraları eşleştirilir. Ad ve iletişim bilgileri gönderilmez.")
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        links = QLabel(brand.SITE or "Çevrim dışı kullanım · Kurum ayarlarında site adresi belirlenmedi.")
        layout.addWidget(links)
        if not brand.SITE: self.setEnabled(False)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Web bağlantı anahtarı")
        layout.addWidget(self.key)
        for label, fn in (("Anahtarı kaydet",self.connect_key),("Kataloğu yayımla",self.refresh),
                          ("Bu cihazdan anahtarı kaldır",self.disable)):
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.clicked.connect(fn)
            layout.addWidget(button)
        line=QHBoxLayout()
        line.addWidget(QLabel("Otomatik katalog kontrolü"))
        self.interval=QComboBox()
        for n in cloud.INTERVALS:
            self.interval.addItem(f"{n} dakikada bir" if n else "Kapalı · Yalnızca elle",n)
        self.interval.setCurrentIndex(self.interval.findData(cloud.minutes()))
        self.interval.activated.connect(self.change_interval)
        line.addWidget(self.interval,1)
        layout.addLayout(line)
        self.network=QNetworkAccessManager(self)
        self.check=QPushButton("Eski ödünçleri kontrol et ve aktar")
        self.check.clicked.connect(self.transition)
        self.manual=QPushButton("Çevrim dışı geçiş · Elle kontrol")
        self.manual.clicked.connect(self.offline)
        self.message=QLabel()
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        for widget in (self.check,self.manual,self.message):layout.addWidget(widget)
        from kutuphane.database import database_connection
        with database_connection() as c:
            if transition.done(c):
                self.check.hide()
                self.manual.hide()
                self.message.setText("Yerel kullanım hazır.")
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.manage=QPushButton()
        self.manage.clicked.connect(self.toggle)
        layout.addWidget(self.manage)
        layout.addStretch()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_status)
        self.timer.start(1500)
        self.update_status()

    def toggle(self):
        from kutuphane.database import transaction
        if not cloud.KEY.exists() or transition.required() or not cloud.minutes():
            QMessageBox.warning(self,"Web","Anahtarı kaydedin, yerel geçişi tamamlayın ve otomatik kontrolü açın.")
            return
        mode=cloud.read(desk.MODE)
        if mode=='closing':
            cloud.publish_now()
            return
        off=mode=='on'
        msg=("Bekleyen talepler ve ayrılmış kitaplar iptal edilecek. Ödünç kayıtları korunacak. Kapatılsın mı?" if off else
             "Bu bilgisayarın kataloğu yayımlanacak. Aktif öğrencilerin sayısal okul numaraları eşleştirme için sunucuya gönderilecek ve şifreli saklanacak. Talepler 30 saniyede bir kontrol edilecek. Açılsın mı?")
        if QMessageBox.question(self,"Web rezervasyonları",msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        if not off:
            with transaction() as db:
                valid=any(re.fullmatch('[0-9]{1,12}',str(r[0])) for r in db.execute('SELECT student_number FROM students WHERE is_active=1'))
            if not valid:
                QMessageBox.warning(self,"Web","Önce sayısal okul numarası olan bir öğrenci ekleyin.")
                return
        with transaction() as db:
            db.execute("BEGIN IMMEDIATE")
            if not off and not db.execute("SELECT 1 FROM books WHERE is_active=1").fetchone():
                QMessageBox.warning(self,"Web","Önce kitap ekleyin.")
                return
            cloud.write(desk.MODE,"closing" if off else "on")
            if off:desk.expire(db,desk.now(),True)
        audit(self.user,"Rezervasyon kapatma istendi" if off else "Rezervasyon açma istendi")
        cloud.write(cloud.STATE,"Web yanıtı bekleniyor…")
        cloud.publish_now()
        self.update_status()

    def change_interval(self,index):
        if desk.MODE.exists() and not self.interval.itemData(index):
            self.interval.setCurrentIndex(self.interval.findData(cloud.minutes()))
            QMessageBox.warning(self,"Web","Önce rezervasyonları kapatın.")
            return
        n=self.interval.itemData(index)
        try:
            cloud.set_minutes(n)
            audit(self.user,f"Katalog kontrolü · {n} dk" if n else "Otomatik yayımlama kapatıldı")
        except OSError:
            self.interval.setCurrentIndex(self.interval.findData(cloud.minutes()))
            QMessageBox.warning(self,"Web","Kontrol süresi kaydedilemedi.")

    def update_status(self):
        self.manage.setText({"on":"Rezervasyonları kapat","closing":"Kapatma bekliyor · Tekrar dene"}.get(cloud.read(desk.MODE),"Rezervasyonları aç"))
        try:
            self.status.setText((cloud.read(cloud.STATE) or "Aktarım bekleniyor.") if cloud.KEY.exists()
                                else "Bağlantı anahtarı kayıtlı değil.")
        except OSError:
            self.status.setText("Bağlantı durumu okunamadı.")

    def connect_key(self):
        key = self.key.text().strip()
        if not re.fullmatch("[a-f0-9]{64}", key):
            QMessageBox.warning(self,"Web","Anahtarı eksiksiz kopyalayın.")
            return
        try:
            if not cloud.SHARED.exists() and not cloud.KEY.exists():
                from kutuphane.database import transaction
                with transaction() as db:
                    db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('ubuntu_local_v1','done')")
                self.check.hide()
                self.manual.hide()
                self.message.setText("Yerel kullanım hazır.")
            cloud.write(cloud.KEY,key)
            audit(self.user,"Web anahtarı kaydedildi")
            cloud.write(cloud.STATE,"Anahtar kaydedildi. Katalog gönderilmedi.")
            self.key.clear()
            self.update_status()
        except OSError:
            QMessageBox.warning(self,"Web","Anahtar kaydedilemedi.")

    def refresh(self):
        if transition.required():
            self.message.setText("Yayımlamadan önce eski ödünçleri kontrol edin.")
            return
        if not cloud.KEY.exists():
            self.key.setFocus()
            return
        if QMessageBox.question(self,"Web","Bu cihazdaki tam liste Web kataloğunun yerini alacak. Devam edilsin mi?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        cloud.write(cloud.STATE,"Gönderiliyor…")
        cloud.publish_now()
        audit(self.user,"Katalog gönderimi başlatıldı")

    def disable(self):
        if desk.MODE.exists():
            QMessageBox.warning(self,"Web","Önce rezervasyonları kapatın ve kapanışın doğrulanmasını bekleyin.")
            return
        if QMessageBox.question(self,"Web","Yeni gönderimler durur. Başlamış aktarım tamamlanabilir. Son liste sitede kalır. Devam edilsin mi?") == QMessageBox.StandardButton.Yes:
            try:
                cloud.KEY.unlink(missing_ok=True)
                audit(self.user,"Web anahtarı kaldırıldı")
                cloud.SIGNATURE.unlink(missing_ok=True)
                self.update_status()
            except OSError:
                QMessageBox.warning(self,"Web","Gönderim durdurulamadı.")

    def transition(self):
        key=cloud.read(cloud.KEY)
        if not key:
            self.message.setText("Önce mevcut Web anahtarını kaydedin.")
            return
        req=QNetworkRequest(QUrl(cloud.ENDPOINT))
        req.setTransferTimeout(18000)
        req.setAttribute(QNetworkRequest.RedirectPolicyAttribute,QNetworkRequest.ManualRedirectPolicy)
        req.setRawHeader(b"X-Library-Key",key.encode())
        req.setRawHeader(b"X-Library-Client",b"ubuntu-local-v1")
        req.setRawHeader(b"Content-Type",b"application/json")
        self.check.setEnabled(False)
        self.manual.setEnabled(False)
        self.message.setText("Eski ödünçler okunuyor…")
        reply=self.network.post(req,b'{"action":"local_export"}')
        reply.finished.connect(lambda:self.received(reply,key))

    def received(self,reply,key):
        reply.deleteLater()
        self.check.setEnabled(True)
        self.manual.setEnabled(True)
        if not self.isVisible() or key!=cloud.read(cloud.KEY):
            self.message.setText("İşlem tamamlanmadı. Yeniden kontrol edin.")
            return
        code=reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)
        if code!=200:
            self.message.setText(f"Liste alınamadı ({code or 'bağlantı hatası'}). Kayıtlar değişmedi. Yeniden deneyin.")
            return
        try:
            data=json.loads(bytes(reply.readAll()))
            if data['frozen'] is not True or not isinstance(data['items'],list):raise ValueError()
        except (ValueError,TypeError,KeyError):
            self.message.setText("Liste doğrulanamadı. Kayıtlar değişmedi.")
            return
        self.commit(data['items'],data.get("holds",0))

    def offline(self):
        from PySide6.QtWidgets import QInputDialog
        answer,ok=QInputDialog.getText(self,"Elle kontrol",
          "Bu seçenek Web kayıtlarını indirmez. Eksik kayıtlar aynı kitabın yeniden verilmesine yol açabilir.\n"
          "Eski ödünçleri bağımsız bir listeyle karşılaştırdıysanız ve eksik olanları yeni ödünçlerden önce\n"
          "elle kaydedecekseniz KONTROL ETTİM yazın. Emin değilseniz vazgeçin.")
        if ok and answer.strip()=="KONTROL ETTİM":self.commit([],0,True)

    def commit(self,items,holds,manual=False):
        from kutuphane.database import database_connection
        try:
            with database_connection() as c:rows=transition.plan(c,items)
            box=QMessageBox(self)
            box.setTextFormat(Qt.PlainText)
            box.setWindowTitle("Ubuntu’ya geçiş")
            message=("Elle kontrol seçildi. Buluttan kayıt alınmayacak." if manual else
                f"{len(rows)} açık ödünç bulundu. {holds} bekleyen rezervasyon ödünce çevrilmeyecek.")
            box.setText(message+"\nÖnce yedek alınacak. Yerel kullanıma geçilsin mi?")
            if rows:box.setDetailedText("\n".join(r[-1] for r in rows))
            box.setStandardButtons(QMessageBox.Yes|QMessageBox.No)
            box.setDefaultButton(QMessageBox.No)
            if box.exec()!=QMessageBox.Yes or not self.isVisible():
                self.message.setText("Geçiş iptal edildi.")
                return
            target=transition.finish(self.user,items,rows)
        except Exception as e:
            self.message.setText("Geçiş yapılmadı. "+(str(e) if isinstance(e,ValueError) else "Yedek ve kayıtları kontrol edin."))
            return
        audit(self.user,"Ubuntu geçişi · "+("elle kontrol" if manual else f"{len(rows)} ödünç"))
        self.check.hide()
        self.manual.hide()
        self.message.setText(f"Yerel kullanım hazır. Aktarılan ödünç sayısı {len(rows)}. Yedek dosyası {target}")
