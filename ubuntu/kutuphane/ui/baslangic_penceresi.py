from kutuphane import brand
"""Birinci asamada proje iskeletini dogrulayan gecici pencere."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from kutuphane.models import SessionUser


class BaslangicPenceresi(QMainWindow):
    """Giris ekrani hazirlanana kadar kullanilacak baslangic penceresi."""

    def __init__(
        self,
        database_path: str,
        database_summary: dict[str, int],
        session_user: SessionUser,
    ) -> None:
        super().__init__()
        self.database_path = database_path
        self.database_summary = database_summary
        self.session_user = session_user
        self.setWindowTitle(brand.NAME)
        self.setMinimumSize(760, 480)
        self._arayuzu_hazirla()

    def _arayuzu_hazirla(self) -> None:
        merkez = QWidget()
        yerlesim = QVBoxLayout(merkez)
        yerlesim.setContentsMargins(60, 60, 60, 60)
        yerlesim.setSpacing(18)
        yerlesim.setAlignment(Qt.AlignmentFlag.AlignCenter)

        okul_basligi = QLabel(brand.SCHOOL)
        okul_basligi.setObjectName("okulBasligi")
        okul_basligi.setAlignment(Qt.AlignmentFlag.AlignCenter)

        kulup_basligi = QLabel("KÜTÜPHANE PROGRAMI")
        kulup_basligi.setObjectName("kulupBasligi")
        kulup_basligi.setAlignment(Qt.AlignmentFlag.AlignCenter)

        bilgi = QLabel(self._veritabani_bilgisi())
        bilgi.setObjectName("bilgiMetni")
        bilgi.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bilgi.setWordWrap(True)

        kapat_dugmesi = QPushButton("Programdan Cik")
        kapat_dugmesi.setFixedWidth(220)
        kapat_dugmesi.clicked.connect(self.close)

        yerlesim.addWidget(okul_basligi)
        yerlesim.addWidget(kulup_basligi)
        kullanici = QLabel(
            f"{self.session_user.full_name} — {self.session_user.role_label}"
        )
        kullanici.setObjectName("oturumBilgisi")
        kullanici.setAlignment(Qt.AlignmentFlag.AlignCenter)
        yerlesim.addWidget(kullanici)
        yerlesim.addSpacing(25)
        yerlesim.addWidget(bilgi)
        yerlesim.addSpacing(25)
        yerlesim.addWidget(kapat_dugmesi, alignment=Qt.AlignmentFlag.AlignCenter)

        self.setCentralWidget(merkez)

    def _veritabani_bilgisi(self) -> str:
        """Baslangic ekraninda gosterilecek veritabani ozetini hazirlar."""
        return (
            "SQLite veritabani hazir.\n\n"
            f"Kitap: {self.database_summary['books']}   "
            f"Ogrenci: {self.database_summary['students']}   "
            f"Odunc: {self.database_summary['loans']}   "
            f"Kullanici: {self.database_summary['users']}\n\n"
            f"Veritabani konumu:\n{self.database_path}"
        )
