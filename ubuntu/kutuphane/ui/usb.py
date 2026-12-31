from PySide6.QtCore import QThread, Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox

from kutuphane.services.usb import scan, write_verified, DataTransferError


class Task(QThread):
    def __init__(self, drive, parent):
        super().__init__(parent)
        self.drive = drive
        self.error = ""
        self.result = None

    def run(self):
        try:
            self.result = scan() if self.drive is None else write_verified(self.drive)
        except DataTransferError as error:
            self.error = str(error)
        except Exception:
            self.error = "İşlem doğrulanamadı. Belleği, boş alanı ve yazma iznini kontrol edin."


def size(n):
    return (f"{n/2**30:.1f} GB" if n >= 2**30 else f"{n/2**20:.1f} MB").replace(".", ",")


class UsbDialog(QDialog):
    def __init__(self, parent, restore=False):
        super().__init__(parent)
        self.restore = restore
        self.source = None
        self.setWindowTitle("USB bellekten geri yükle" if restore else "USB belleğe yedekle")
        self.resize(565, 340)
        self.saved = None
        self.busy = False
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Yedeğin bulunduğu USB belleği seçin" if restore else "Yedek alınacak USB belleği seçin"))
        self.targets = QComboBox()
        self.targets.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        layout.addWidget(self.targets)
        self.info = QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        notice = QLabel("Öğrenci bilgileri dâhil tüm kayıtlar şifrelenmeden kopyalanır. "
                        "Hedefi kontrol edin. Doğrulama bitene kadar belleği çıkarmayın.")
        if restore:
            notice.setText("Bellekteki tarihli KTP_USB_…db dosyasını seçin. Geri yüklemeden önce onayınız istenecek.")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        self.refresh = QPushButton("Yenile")
        self.cancel = QPushButton("Vazgeç")
        self.save = QPushButton("Yedek dosyasını seç" if restore else "Yedekle ve doğrula")
        for button in (self.refresh, self.cancel, self.save):
            button.setAutoDefault(False)
            buttons.addWidget(button)
        self.targets.currentIndexChanged.connect(self.describe)
        self.refresh.clicked.connect(lambda: self.start(None))
        self.cancel.clicked.connect(self.reject)
        self.save.clicked.connect(self.proceed)
        self.start(None)

    def proceed(self):
        drive = self.targets.currentData()
        if not drive or self.busy:
            return
        if not self.restore:
            self.start(drive)
            return
        from PySide6.QtWidgets import QFileDialog
        from PySide6.QtCore import QUrl
        picker = QFileDialog(self, "USB yedeğini seçin")
        picker.setOption(QFileDialog.DontUseNativeDialog, True)
        picker.setFileMode(QFileDialog.ExistingFile)
        picker.setNameFilter("Kütüphane yedekleri (*.db *.DB)")
        picker.setDirectory(str(drive.path))
        picker.setSidebarUrls([QUrl.fromLocalFile(str(drive.path))])
        picker.setLabelText(QFileDialog.Accept, "Seç")
        picker.setLabelText(QFileDialog.Reject, "Vazgeç")
        if picker.exec() and picker.selectedFiles():
            self.source = (drive, picker.selectedFiles()[0])
            self.accept()
        picker.deleteLater()

    def describe(self):
        drive = self.targets.currentData()
        self.save.setEnabled(bool(drive and (self.restore or not drive.readonly) and not self.busy))
        if drive:
            warning = "  •  Yazma izni yok" if drive.readonly and not self.restore else ""
            self.info.setText(f"{drive.path}\nKapasite  {size(drive.total)}     Boş alan  {size(drive.free)}{warning}")
        elif self.targets.count():
            self.info.setText("Birden fazla bellek bulundu. Hedefi seçin.")
        else:
            self.info.setText("Bağlı USB bellek bulunamadı. Dosyalar’da belleği açın ve Yenile’ye basın.")

    def start(self, drive):
        if self.busy:
            return
        self.busy = True
        for widget in (self.refresh, self.targets, self.save, self.cancel):
            widget.setEnabled(False)
        self.info.setText("Yedek oluşturuluyor ve doğrulanıyor…" if drive else "USB bellekler aranıyor…")
        self.job = Task(drive, self)
        self.job.finished.connect(self.finished_job)
        self.job.start()

    def finished_job(self):
        job = self.job
        job.deleteLater()
        self.busy = False
        self.refresh.setEnabled(True)
        self.cancel.setEnabled(True)
        self.targets.clear()
        if job.error:
            self.info.setText(job.error + " Listeyi yenileyin.")
        elif job.drive:
            self.saved = job.result
            self.accept()
        else:
            self.targets.setEnabled(True)
            for drive in job.result:
                self.targets.addItem(f"{drive.label}  ·  {drive.path}", drive)
            if self.targets.count() > 1:
                self.targets.setCurrentIndex(-1)
            self.describe()

    def reject(self):
        if not self.busy:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            super().closeEvent(event)
