"""Kullanıcı adı ve parola isteyen giriş penceresi."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from kutuphane.models import SessionUser
from kutuphane.services import AuthService
from kutuphane.config import kaynak_yolu


class GirisDialog(QDialog):
    def __init__(self, auth_service: AuthService) -> None:
        super().__init__()
        self.auth_service = auth_service
        self.session_user: SessionUser | None = None
        self.setWindowTitle("Kullanıcı Girişi")
        self.setMinimumWidth(470)
        self._arayuzu_hazirla()

    def _arayuzu_hazirla(self) -> None:
        yerlesim = QVBoxLayout(self)
        yerlesim.setContentsMargins(36, 34, 36, 34)
        yerlesim.setSpacing(18)


        okul = QLabel("Kütüphane Programı")
        okul.setObjectName("okulBasligi")
        okul.setAlignment(Qt.AlignmentFlag.AlignCenter)


        self.kullanici_adi = QLineEdit()
        self.kullanici_adi.setPlaceholderText("Kullanıcı adınız")

        self.parola = QLineEdit()
        self.parola.setPlaceholderText("Parolanız")
        self.parola.setEchoMode(QLineEdit.EchoMode.Password)
        self.parola.returnPressed.connect(self._giris_yap)

        parola_goster = QCheckBox("Parolayı göster")
        parola_goster.toggled.connect(
            lambda checked: self.parola.setEchoMode(
                QLineEdit.EchoMode.Normal
                if checked
                else QLineEdit.EchoMode.Password
            )
        )

        form = QFormLayout()
        form.addRow("Kullanıcı adı:", self.kullanici_adi)
        form.addRow("Parola:", self.parola)
        form.addRow("", parola_goster)

        giris_dugmesi = QPushButton("Giriş Yap")
        giris_dugmesi.setDefault(True)
        giris_dugmesi.clicked.connect(self._giris_yap)

        cikis_dugmesi = QPushButton("Programdan Çık")
        cikis_dugmesi.setObjectName("ikincilDugme")
        cikis_dugmesi.clicked.connect(self.reject)

        yerlesim.addWidget(okul)
        yerlesim.addSpacing(12)
        yerlesim.addLayout(form)
        yerlesim.addWidget(giris_dugmesi)
        yerlesim.addWidget(cikis_dugmesi)


        self.kullanici_adi.setFocus()

    def _giris_yap(self) -> None:
        self.session_user = self.auth_service.authenticate(
            self.kullanici_adi.text(),
            self.parola.text(),
        )

        if self.session_user is None:
            QMessageBox.warning(
                self,
                "Giriş Başarısız",
                "Kullanıcı adı veya parola hatalı.",
            )
            self.parola.clear()
            self.parola.setFocus()
            return

        self.accept()
