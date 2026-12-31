"""Genel ayarlar, kullanicilar, Excel ve yedekleme ekrani."""

from .journal import audit
from datetime import datetime
from kutuphane.services.backups import Backups
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from kutuphane.models import LIBRARIAN_ROLE, ROLE_LABELS, SessionUser
from kutuphane.services import (
    AuthenticationError,
    AuthService,
    DataTransferError,
    DataTransferService,
    SettingsError,
    SettingsService,
)
from kutuphane.ui.odunc_pencereleri import configure_table


class YeniKullaniciDialog(QDialog):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Yeni Kullanıcı")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.full_name = QLineEdit()
        self.username = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.role = QComboBox()
        self.role.addItem(ROLE_LABELS[LIBRARIAN_ROLE], LIBRARIAN_ROLE)
        self.role.addItem(ROLE_LABELS["admin"], "admin")
        form.addRow("Ad soyad:", self.full_name)
        form.addRow("Kullanıcı adı:", self.username)
        form.addRow("Parola:", self.password)
        form.addRow("Rol:", self.role)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addLayout(form)
        layout.addWidget(buttons)


class AyarlarPenceresi(QDialog):
    def __init__(self, user: SessionUser) -> None:
        super().__init__()
        self.user = user
        self.settings = SettingsService()
        self.transfer = DataTransferService()
        self.auth = AuthService()
        self.setWindowTitle("Ayarlar")
        self.resize(850, 620)
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        title = QLabel("Ayarlar")
        title.setObjectName("pageTitle")
        tabs = QTabWidget()
        if self.user.has_permission("settings_manage"):
            tabs.addTab(self._general_tab(), "Genel")
        from .kategoriler import Categories
        if self.user.has_permission("category_view"):
            tabs.addTab(Categories(self.user), "Kitap Kategorileri")
        if self.user.has_permission("settings_manage"):
            tabs.addTab(self._users_tab(), "Kullanıcılar")
            tabs.addTab(self._excel_tab(), "Excel İşlemleri")
            tabs.addTab(self._backup_tab(), "Yedekleme")
            from .webpanel import WebPanel
            tabs.addTab(WebPanel(self.user), "Web")
        elif self.user.has_permission("category_view"):
            status = QLabel(Backups().status() + "\n\nYedekleri yalnızca yönetici yönetebilir.")
            status.setWordWrap(True)
            tabs.addTab(status, "Yedekleme")
        close = QPushButton("Kapat")
        close.setObjectName("ikincilDugme")
        close.clicked.connect(self.accept)
        layout.addWidget(title)
        layout.addWidget(tabs, 1)
        layout.addWidget(close)

    def _general_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        form = QFormLayout()
        self.default_days = QSpinBox()
        self.default_days.setRange(1, 365)
        self.default_days.setValue(self.settings.get_int("default_loan_days", 14))
        self.max_loans = QSpinBox()
        self.max_loans.setRange(1, 20)
        self.max_loans.setValue(self.settings.get_int("max_active_loans", 3))
        form.addRow("Varsayılan ödünç süresi (gün):", self.default_days)
        form.addRow("Bir öğrencinin alabileceği kitap:", self.max_loans)
        save = QPushButton("Ayarları Kaydet")
        save.clicked.connect(self._save_settings)
        layout.addLayout(form)
        layout.addWidget(save)
        from .journal import history
        events=QPushButton("İşlem günlüğü")
        events.clicked.connect(lambda: history(self))
        layout.addWidget(events)
        layout.addStretch(1)
        return widget

    def _users_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        self.users_table = QTableWidget()
        configure_table(
            self.users_table,
            ("Kullanıcı Adı", "Ad Soyad", "Rol", "Durum", "Son Giriş"),
        )
        self.users_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        add = QPushButton("Yeni Kullanıcı")
        add.clicked.connect(self._add_user)
        layout.addWidget(self.users_table)
        layout.addWidget(add)
        self._refresh_users()
        return widget

    def _excel_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        import_group = QGroupBox("Excel'den İçeri Aktar")
        import_layout = QHBoxLayout(import_group)
        books_import = QPushButton("Kitapları İçe Aktar")
        students_import = QPushButton("Öğrencileri İçe Aktar")
        books_import.clicked.connect(lambda: self._import("books"))
        students_import.clicked.connect(lambda: self._import("students"))
        import_layout.addWidget(books_import)
        update = QPushButton("Excel’den Güncelle")
        update.clicked.connect(lambda: self._import("update"))
        import_layout.addWidget(update)
        import_layout.addWidget(students_import)

        export_group = QGroupBox("Excel'e Aktar")
        export_layout = QVBoxLayout(export_group)
        options = (
            ("Kitap Listesi", "books"),
            ("Öğrenci Listesi", "students"),
            ("Ödünç Verilen Kitaplar", "loans"),
            ("Geciken Kitaplar", "overdue"),
        )
        for label, key in options:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, selected=key: self._export(selected))
            export_layout.addWidget(button)

        layout.addWidget(QLabel("Kitap listesi (.xlsx) için zorunlu başlıklar: Kitap Numarası, Kitap Adı, Yazar"))
        layout.addWidget(import_group)
        layout.addWidget(export_group)
        layout.addStretch(1)
        return widget

    def _backup_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        info = QLabel(
            "Veritabanının tarih ve saat bilgili güvenli bir kopyasını oluşturur."
        )
        info.setWordWrap(True)
        backup = QPushButton("Veritabanını Yedekle")
        backup.clicked.connect(self._backup)
        restore_info = QLabel(
            "Geri yükleme, mevcut veritabanını otomatik olarak koruduktan sonra "
            "seçilen yedekteki tüm kayıtları yükler."
        )
        restore_info.setWordWrap(True)
        restore = QPushButton("Yedekten Geri Yükle")
        restore.setObjectName("tehlikeliDugme")
        restore.clicked.connect(self._restore)
        auto = QLabel("Günlük, kapanış ve Excel aktarımı öncesi yedekler 30 gün saklanır. "
                      "Elle alınan yedekler ve USB kopyaları otomatik silinmez.")
        auto.setWordWrap(True)
        layout.addWidget(auto)
        self.last_backup = QLabel(Backups().status())
        layout.addWidget(self.last_backup)
        layout.addWidget(info)
        layout.addWidget(backup)
        usb = QPushButton("USB belleğe yedekle…")
        usb.clicked.connect(self._usb)
        layout.addWidget(usb)
        folder = QPushButton("Otomatik yedekleri göster")
        folder.clicked.connect(self._open_folder)
        layout.addWidget(folder)
        layout.addSpacing(20)
        layout.addWidget(restore_info)
        layout.addWidget(restore)
        from_usb = QPushButton("USB bellekten geri yükle…")
        from_usb.clicked.connect(self._restore_usb)
        layout.addWidget(from_usb)
        layout.addStretch(1)
        return widget

    def _save_settings(self) -> None:
        if not self.user.has_permission("settings_manage"):
            return
        try:
            self.settings.update_loan_settings(
                self.default_days.value(), self.max_loans.value()
            )
        except SettingsError as error:
            QMessageBox.warning(self, "Ayar Hatası", str(error))
            return
        QMessageBox.information(self, "Kaydedildi", "Ayarlar kaydedildi.")
        audit(self.user,"Ödünç kuralları güncellendi")

    def _refresh_users(self) -> None:
        if not self.user.has_permission("settings_manage"):
            return
        users = self.auth.list_users()
        self.users_table.setRowCount(len(users))
        for row_index, user in enumerate(users):
            values = (
                user["username"], user["full_name"], ROLE_LABELS.get(user["role"], user["role"]),
                "Aktif" if user["is_active"] else "Pasif", user["last_login_at"] or "-",
            )
            for column, value in enumerate(values):
                self.users_table.setItem(row_index, column, QTableWidgetItem(str(value)))

    def _add_user(self) -> None:
        if not self.user.has_permission("settings_manage"):
            return
        dialog = YeniKullaniciDialog()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.auth.create_user(
                dialog.username.text(), dialog.full_name.text(), dialog.password.text(),
                dialog.role.currentData(), self.user,
            )
        except AuthenticationError as error:
            QMessageBox.warning(self, "Kullanıcı Eklenemedi", str(error))
            return
        audit(self.user,"Kullanıcı oluşturuldu")
        self._refresh_users()

    def _confirm_restore(self, count):
        return QMessageBox.question(
            self, "Silinen kitapları yeniden etkinleştir",
            f"Excel dosyasındaki {count} kayıt daha önce silinen kitaplarla eşleşiyor.\n"
            "Bu kitaplar eski numaraları ve ödünç geçmişleriyle geri getirilecek. "
            "Excel’de dolu alanlar, raf ve adet bilgileri dahil güncellenecek. "
            "Aktif kayıtlar değişmeyecek.\n\nAktarıma devam edilsin mi? "
            "Hayır seçerseniz tüm aktarım iptal edilir.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def _review_books(self, summary, details, absent):
        from PySide6.QtWidgets import QPlainTextEdit, QCheckBox
        dlg = QDialog(self)
        dlg.setWindowTitle("Excel’den Güncelle • Önizleme")
        dlg.resize(690, 480)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(summary))
        layout.addWidget(QLabel("Eşleştirme demirbaş numarasına göredir. Boş alanlar mevcut bilgileri silmez."))
        log = QPlainTextEdit()
        log.setReadOnly(True)
        log.setPlainText("\n".join(details or ["Değişiklik yok."]))
        layout.addWidget(log, 2)
        disable = QCheckBox(f"Excel’de olmayan {len(absent)} kitabı pasife al (yalnız tam katalog için)")
        if absent:
            layout.addWidget(QLabel("Listede bulunmayan kitaplar varsayılan olarak korunur."))
            missing = QPlainTextEdit()
            missing.setReadOnly(True)
            missing.setPlainText("\n".join(absent))
            layout.addWidget(missing, 1)
            layout.addWidget(disable)
        buttons = QDialogButtonBox()
        apply = buttons.addButton("Uygula", QDialogButtonBox.AcceptRole)
        cancel = buttons.addButton("Vazgeç", QDialogButtonBox.RejectRole)
        cancel.setDefault(True)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        if not dlg.exec():
            return None
        if disable.isChecked():
            if QMessageBox.question(self, "Pasife alma onayı",
                    f"Diğer bölümler dahil {len(absent)} kitap pasife alınacak. Devam edilsin mi?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return None
            return 'disable'
        return 'keep'

    def _import(self, kind: str) -> None:
        if not self.user.has_permission("settings_manage"):
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Excel Dosyası Seç", "", "Excel Dosyası (*.xlsx)"
        )
        if not path:
            return
        try:
            if kind == "update":
                result = self.transfer.import_books(path, review=self._review_books)
                if result is not None:
                    audit(self.user, "Excel güncellemesi · " + result)
                    self.last_backup.setText(Backups(self.transfer.database_path).status())
                    QMessageBox.information(self, "Excel güncellemesi", result)
                return
            if kind == "students":
                from kutuphane.ui.student_import import StudentProgress
                result = StudentProgress(self, self.transfer, path).run_import()
                self.last_backup.setText(Backups().status())
            else:
                Backups(self.transfer.database_path).save("kitap")
                self.last_backup.setText(Backups().status())
                result = self.transfer.import_books(path, confirm_restore=self._confirm_restore)
        except DataTransferError as error:
            QMessageBox.warning(self, "İçe Aktarma Hatası", str(error))
            return
        message = f"İçe aktarılan kayıt: {result['imported']}"
        audit(self.user,("Öğrenci" if kind=="students" else "Kitap")+f" içe aktarıldı · {result['imported']}")
        if "duplicates" in result:
            message += f"\nZaten kayıtlı veya tekrarlanan numara: {result['duplicates']}\nGeçersiz satır: {len(result['errors'])}"
        if "restored" in result:
            message += f"\nYeni kitap: {result['imported']-result['restored']}\nYeniden etkinleştirilen: {result['restored']}"
        if "sheet" in result:
            message += f"\nSayfa: {result['sheet']}\nAtlanan satır: {len(result['errors'])}"
        if result["errors"]:
            message += "\n\nHatalar:\n" + "\n".join(result["errors"][:15])
        QMessageBox.information(self, "İçe Aktarma Sonucu", message)

    def _export(self, kind: str) -> None:
        if not self.user.has_permission("settings_manage"):
            return
        names = {
            "books": "kitap_listesi.xlsx",
            "students": "ogrenci_listesi.xlsx",
            "loans": "odunc_verilenler.xlsx",
            "overdue": "geciken_kitaplar.xlsx",
        }
        path, _ = QFileDialog.getSaveFileName(
            self, "Excel Dosyasını Kaydet", names[kind], "Excel Dosyası (*.xlsx)"
        )
        if not path:
            return
        functions = {
            "books": self.transfer.export_books,
            "students": self.transfer.export_students,
            "loans": self.transfer.export_active_loans,
            "overdue": self.transfer.export_overdue_loans,
        }
        try:
            saved = functions[kind](path)
            audit(self.user,"Excel dışa aktarıldı · "+names[kind])
        except DataTransferError as error:
            QMessageBox.warning(self, "Dışa Aktarma Hatası", str(error))
            return
        QMessageBox.information(self, "Dosya Oluşturuldu", str(saved))

    def _open_folder(self):
        if not self.user.has_permission("settings_manage"):
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(Backups().folder))):
            QMessageBox.warning(self, "Klasör açılamadı", str(Backups().folder))

    def _usb(self):
        if not self.user.has_permission("settings_manage"):
            return
        from .usb import UsbDialog
        dialog = UsbDialog(self)
        if dialog.exec() and dialog.saved:
            audit(self.user, "USB yedeği alındı ve doğrulandı")
            self.last_backup.setText(Backups().status())
            QMessageBox.information(self, "USB yedeği doğrulandı",
                f"Dosya bütünlüğü kontrol edildi.\n{dialog.saved}\n"
                "Belleği çıkarmadan önce Dosyalar’dan güvenle çıkarın.")
        dialog.deleteLater()

    def _backup(self) -> None:
        if not self.user.has_permission("settings_manage"):
            return
        default_name = "kutuphane_yedek_" + datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + ".db"
        path, _ = QFileDialog.getSaveFileName(
            self, "Yedek Dosyasını Kaydet", default_name, "SQLite Yedeği (*.db)"
        )
        if not path:
            return
        try:
            saved = Backups().save("manuel", destination=path)
            audit(self.user,"Yedek alındı")
            self.last_backup.setText(Backups().status())
        except DataTransferError as error:
            QMessageBox.warning(self, "Yedekleme Hatası", str(error))
            return
        QMessageBox.information(self, "Yedek Oluşturuldu", str(saved))

    def _restore_usb(self):
        if not self.user.has_permission("settings_manage"):
            return
        from .usb import UsbDialog
        dialog = UsbDialog(self, restore=True)
        if dialog.exec() and dialog.source:
            drive, path = dialog.source
            self._confirm_backup_file(path, drive)
        dialog.deleteLater()

    def _restore(self) -> None:
        if not self.user.has_permission("settings_manage"):
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Geri Yüklenecek Yedeği Seç", "", "SQLite Yedeği (*.db);;Tüm Dosyalar (*)"
        )
        if not path:
            return
        self._confirm_backup_file(path)

    def _confirm_backup_file(self, path, drive=None):
        if not self.user.has_permission("settings_manage"):
            return
        from html import escape
        answer = QMessageBox.question(
            self,
            "Yedekten Geri Yükleme",
            f"<p><b>{escape(str(path))}</b></p>"
            "Seçilen yedekteki kitap, öğrenci, ödünç ve kullanıcı kayıtları "
            "mevcut kayıtların yerine yüklenecek.<br><br>"
            "Mevcut veritabanının güvenlik kopyası otomatik alınacaktır. "
            "Devam etmek istiyor musunuz?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if drive is None:
                safety_path = self.transfer.restore_database(path)
            else:
                from kutuphane.services.usb import restore_from_usb
                safety_path = restore_from_usb(drive, path, self.transfer)
            audit(self.user,"Yedek geri yüklendi")
        except DataTransferError as error:
            QMessageBox.critical(self, "Geri Yükleme Hatası", str(error))
            return

        QMessageBox.information(
            self,
            "Geri Yükleme Tamamlandı",
            "Yedek başarıyla yüklendi.\n\n"
            "Önceki verilerin güvenlik yedeği:\n"
            f"{safety_path}\n\n"
            "Değişikliklerin güvenli uygulanması için program şimdi kapanacak. "
            "Programı yeniden açın.",
        )
        self.accept()
        application = QApplication.instance()
        if application is not None:
            application.quit()
