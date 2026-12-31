"""İlk çalıştırmada yönetici hesabını oluşturan pencere."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from kutuphane.services import AuthenticationError, AuthService


class IlkYoneticiDialog(QDialog):
    def __init__(self, auth_service: AuthService) -> None:
        super().__init__()
        self.auth_service = auth_service
        self.setWindowTitle("İlk Yönetici Hesabı")
        self.setMinimumWidth(470)
        self._arayuzu_hazirla()

    def _arayuzu_hazirla(self) -> None:
        ana_yerlesim = QVBoxLayout(self)
        ana_yerlesim.setContentsMargins(32, 28, 32, 28)
        ana_yerlesim.setSpacing(18)

        baslik = QLabel("İlk Yönetici Hesabını Oluşturun")
        baslik.setObjectName("formBasligi")
        baslik.setAlignment(Qt.AlignmentFlag.AlignCenter)

        aciklama = QLabel(
            "Programda henüz kullanıcı bulunmuyor. Bu hesap tüm yönetim "
            "işlemlerini yapabilecektir."
        )
        aciklama.setWordWrap(True)
        aciklama.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.ad_soyad = QLineEdit()
        self.ad_soyad.setPlaceholderText("Örnek: Ayşe Yılmaz")

        self.kullanici_adi = QLineEdit()
        self.kullanici_adi.setPlaceholderText("Örnek: yonetici")

        self.parola = QLineEdit()
        self.parola.setEchoMode(QLineEdit.EchoMode.Password)

        self.parola_tekrar = QLineEdit()
        self.parola_tekrar.setEchoMode(QLineEdit.EchoMode.Password)

        parola_goster = QCheckBox("Parolaları göster")
        parola_goster.toggled.connect(self._parolayi_goster)

        form = QFormLayout()
        form.setSpacing(12)
        form.addRow("Ad soyad:", self.ad_soyad)
        form.addRow("Kullanıcı adı:", self.kullanici_adi)
        form.addRow("Parola:", self.parola)
        form.addRow("Parola tekrar:", self.parola_tekrar)
        form.addRow("", parola_goster)

        bilgi = QLabel(
            "Parola en az 8 karakter olmalı; büyük harf, küçük harf ve rakam içermelidir."
        )
        bilgi.setObjectName("yardimMetni")
        bilgi.setWordWrap(True)

        dugmeler = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        dugmeler.button(QDialogButtonBox.StandardButton.Save).setText("Hesabı Oluştur")
        dugmeler.button(QDialogButtonBox.StandardButton.Cancel).setText("Vazgeç")
        dugmeler.accepted.connect(self._hesap_olustur)
        dugmeler.rejected.connect(self.reject)

        ana_yerlesim.addWidget(baslik)
        ana_yerlesim.addWidget(aciklama)
        ana_yerlesim.addLayout(form)
        ana_yerlesim.addWidget(bilgi)
        ana_yerlesim.addWidget(dugmeler)

    def _parolayi_goster(self, goster: bool) -> None:
        mode = (
            QLineEdit.EchoMode.Normal
            if goster
            else QLineEdit.EchoMode.Password
        )
        self.parola.setEchoMode(mode)
        self.parola_tekrar.setEchoMode(mode)

    def _hesap_olustur(self) -> None:
        if self.parola.text() != self.parola_tekrar.text():
            QMessageBox.warning(self, "Parola Hatası", "Parolalar aynı değil.")
            return

        try:
            self.auth_service.create_initial_admin(
                username=self.kullanici_adi.text(),
                full_name=self.ad_soyad.text(),
                password=self.parola.text(),
            )
        except AuthenticationError as error:
            QMessageBox.warning(self, "Hesap Oluşturulamadı", str(error))
            return

        QMessageBox.information(
            self,
            "Hesap Oluşturuldu",
            "Yönetici hesabı başarıyla oluşturuldu. Şimdi giriş yapabilirsiniz.",
        )
        self.accept()
