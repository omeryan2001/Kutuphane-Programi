"""Öğrenci Excel aktarımı sırasında Qt olay döngüsünü açık tutar."""
from datetime import datetime
from time import monotonic
from PySide6.QtCore import QThread, Signal, Qt, Slot
from PySide6.QtWidgets import QDialog, QLabel, QProgressBar, QVBoxLayout
from kutuphane.services.backups import Backups
from kutuphane.services.data_transfer_service import DataTransferError


class StudentWorker(QThread):
    progress = Signal(str, int, int)

    def __init__(self, transfer, path, parent):
        super().__init__(parent)
        self.transfer = transfer
        self.path = path
        self.result = None
        self.error = None

    def run(self):
        start = monotonic()
        stage = "Ön yedekleme"
        try:
            Backups(self.transfer.database_path).save("ogrenci")
            stage = "Öğrenci aktarımı"
            self.progress.emit("Excel dosyası okunuyor…", 0, 0)
            self.result = self.transfer.import_students(self.path, self.progress.emit)
            log = " ".join(f"{k}={self.result[k]}" for k in ("imported","duplicates"))
            log += f" errors={len(self.result['errors'])}"
        except Exception as exc:
            log = f"{stage} {type(exc).__name__}"
            detail = str(exc) if isinstance(exc, DataTransferError) else "Dosyayı ve veritabanı erişimini kontrol edin."
            self.error = f"{stage} başarısız. Yeni kayıt eklenmedi.\n{detail}"
        try:
            with (self.transfer.database_path.parent/"ogrenci_aktarim.log").open("a",encoding="utf8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {monotonic()-start:.2f}s {log}\n")
        except OSError:
            pass


class StudentProgress(QDialog):
    def __init__(self, parent, transfer, path):
        super().__init__(parent)
        self.setWindowTitle("Öğrenci listesi aktarılıyor")
        self.setMinimumWidth(420)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        box = QVBoxLayout(self)
        self.label = QLabel("Veritabanı yedekleniyor…")
        self.bar = QProgressBar()
        self.bar.setRange(0,0)
        box.addWidget(self.label)
        box.addWidget(self.bar)
        self.worker = StudentWorker(transfer, path, self)
        self.worker.progress.connect(self.update_progress)
        self.worker.finished.connect(self.accept)

    @Slot(str,int,int)
    def update_progress(self, text, current, total):
        self.label.setText(text)
        self.bar.setRange(0,total)
        self.bar.setValue(current)
        self.bar.setFormat("%v / %m   •   %p%")

    def reject(self):
        if not self.worker.isRunning():
            super().reject()

    def run_import(self):
        self.worker.start()
        self.exec()
        self.worker.wait()
        self.deleteLater()
        if self.worker.error:
            raise DataTransferError(self.worker.error)
        return self.worker.result
