"""Uygulamanin ana kontrol paneli."""

from dataclasses import dataclass
from datetime import date
from PySide6.QtCore import QTimer
from kutuphane.services.backups import Backups, DataTransferError

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from kutuphane.models import SessionUser
from kutuphane.config import kaynak_yolu


@dataclass(frozen=True, slots=True)
class MenuItem:
    key: str
    title: str
    description: str
    symbol: str
    permission: str | None


MENU_ITEMS = (
    MenuItem("books", "Kitaplar", "Kitap kayıtlarını görüntüleyin ve yönetin.", "K", "book_search"),
    MenuItem("students", "Öğrenciler", "Öğrenci kayıtlarını görüntüleyin ve yönetin.", "O", "student_search"),
    MenuItem("loan", "Kitap Ödünç Verme", "Öğrenciye kitap ödünç verin.", "V", "loan_create"),
    MenuItem("return", "Kitap İade", "Ödünç alınan kitabı iade alın.", "I", "loan_return"),
    MenuItem("search", "Kitap Arama", "Kitap adı, yazar veya ISBN ile arayın.", "A", "book_search"),
    MenuItem("overdue", "Geciken Kitaplar", "Teslim tarihi geçen kitapları inceleyin.", "G", "overdue_view"),
    MenuItem("reports", "Raporlar", "İstatistikleri ve raporları görüntüleyin.", "R", "reports_view"),
    MenuItem("ai_assistant", "Yapay Zekâ Asistanı", "Yerel sohbet ve akıllı kitap önerileri.", "YZ", "book_search"),
    MenuItem("settings", "Ayarlar", "Kullanıcı ve program ayarlarını yönetin.", "Y", "settings_manage"),
    MenuItem("exit", "Programdan Çıkış", "Uygulamayı güvenli biçimde kapatın.", "X", None),
)


class MenuButton(QPushButton):
    """Başlık, simge ve açıklama içeren büyük menü düğmesi."""

    def __init__(self, item: MenuItem) -> None:
        super().__init__()
        self.item = item
        self.setObjectName("menuButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(250, 128)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 15, 18, 15)
        layout.setSpacing(5)

        top_layout = QHBoxLayout()
        symbol = QLabel(item.symbol)
        symbol.setObjectName("menuSymbol")
        symbol.setFixedSize(38, 38)
        symbol.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel(item.title)
        title.setObjectName("menuTitle")
        title.setWordWrap(True)

        top_layout.addWidget(symbol)
        top_layout.addWidget(title, 1)

        description = QLabel(item.description)
        description.setObjectName("menuDescription")
        description.setWordWrap(True)
        description.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        for widget in (symbol, title):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout.addLayout(top_layout)
        layout.addWidget(description)


class StatCard(QFrame):
    def __init__(self, title: str, value: int, color: str) -> None:
        super().__init__()
        self.setObjectName("statCard")
        self.setStyleSheet(f"QFrame#statCard {{ border-top: 4px solid {color}; }}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)

        self.value_label = QLabel(str(value))
        self.value_label.setObjectName("statValue")
        title_label = QLabel(title)
        title_label.setObjectName("statTitle")

        layout.addWidget(self.value_label)
        layout.addWidget(title_label)


class AnaPanel(QMainWindow):
    menu_selected = Signal(str)

    def __init__(
        self,
        session_user: SessionUser,
        dashboard_summary: dict[str, int],
    ) -> None:
        super().__init__()
        self.session_user = session_user
        self.dashboard_summary = dashboard_summary
        self.stat_cards: dict[str, StatCard] = {}
        self.setWindowTitle("Kütüphane Programı")
        self.resize(1180, 790)
        self.setMinimumSize(940, 680)
        self._arayuzu_hazirla()

    def _arayuzu_hazirla(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(26, 20, 26, 24)
        root.setSpacing(18)

        root.addLayout(self._ust_bolum())
        root.addLayout(self._hizli_arama())
        root.addLayout(self._istatistikler())

        menu_title = QLabel("İşlemler")
        menu_title.setObjectName("sectionTitle")
        root.addWidget(menu_title)
        root.addLayout(self._menu_grid())

        self.setCentralWidget(central)
        self.backups = Backups()
        self.backup_label = QLabel()
        self.statusBar().addPermanentWidget(self.backup_label)
        self.last_day = None
        self.backup_timer = QTimer(self)
        self.backup_timer.timeout.connect(self.daily)
        self.backup_timer.start(60000)
        self.daily()

    def daily(self):
        if self.last_day != date.today():
            try:
                self.backups.save("gunluk")
                self.last_day = date.today()
                self.statusBar().clearMessage()
            except DataTransferError as exc:
                self.statusBar().showMessage("Günlük yedek alınamadı")
                self.backup_label.setToolTip(str(exc))
        self.backup_label.setText(self.backups.status())

    def backup_on_exit(self):
        self.backup_timer.stop()
        try:
            self.backups.save("kapanis")
        except DataTransferError as exc:
            QMessageBox.warning(None, "Kapanış yedeği alınamadı", str(exc))

    def _ust_bolum(self) -> QHBoxLayout:
        layout = QHBoxLayout()


        titles = QVBoxLayout()
        school = QLabel("Kütüphane Programı")
        school.setObjectName("dashboardSchool")
        titles.addWidget(school)

        user_box = QFrame()
        user_box.setObjectName("userBox")
        user_layout = QVBoxLayout(user_box)
        user_layout.setContentsMargins(18, 10, 18, 10)
        user_name = QLabel(self.session_user.full_name)
        user_name.setObjectName("userName")
        role = QLabel(self.session_user.role_label)
        role.setObjectName("userRole")
        user_name.setAlignment(Qt.AlignmentFlag.AlignRight)
        role.setAlignment(Qt.AlignmentFlag.AlignRight)
        user_layout.addWidget(user_name)
        user_layout.addWidget(role)

        layout.addSpacing(10)
        layout.addLayout(titles)
        layout.addStretch(1)
        layout.addWidget(user_box)
        return layout

    def _hizli_arama(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(10)

        self.quick_search = QLineEdit()
        self.quick_search.setObjectName("quickSearch")
        self.quick_search.setPlaceholderText(
            "Kitap adı, yazar, raf, ISBN veya öğrenci numarası yazın..."
        )
        self.quick_search.returnPressed.connect(self._hizli_arama_yap)

        search_button = QPushButton("Hızlı Ara")
        search_button.setObjectName("searchButton")
        search_button.setFixedWidth(140)
        search_button.clicked.connect(self._hizli_arama_yap)

        layout.addWidget(self.quick_search, 1)
        layout.addWidget(search_button)
        return layout

    def _istatistikler(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(12)

        cards = (
            ("total_books", "Toplam Kitap", "#315986"),
            ("total_students", "Toplam Öğrenci", "#287271"),
            ("active_loans", "Ödünç Verilen", "#B7791F"),
            ("available_books", "Kütüphanede", "#2F855A"),
            ("overdue_loans", "Geciken", "#C53030"),
        )

        for key, title, color in cards:
            card = StatCard(title, self.dashboard_summary.get(key, 0), color)
            self.stat_cards[key] = card
            layout.addWidget(card)
        return layout

    def _menu_grid(self) -> QGridLayout:
        grid = QGridLayout()
        grid.setSpacing(13)

        for index, item in enumerate(MENU_ITEMS):
            button = MenuButton(item)
            allowed = (
                item.permission is None
                or self.session_user.has_permission(item.permission)
            )
            button.setEnabled(allowed)

            if not allowed:
                button.setToolTip("Bu işlem yalnızca yönetici tarafından kullanılabilir.")

            button.clicked.connect(
                lambda checked=False, selected=item: self._menu_ac(selected)
            )
            grid.addWidget(button, index // 3, index % 3)

        for column in range(3):
            grid.setColumnStretch(column, 1)
        return grid

    def _menu_ac(self, item: MenuItem) -> None:
        if item.key == "exit":
            answer = QMessageBox.question(
                self,
                "Programdan Çıkış",
                "Programı kapatmak istediğinizden emin misiniz?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.close()
            return

        self.menu_selected.emit(item.key)

    def update_summary(self, summary: dict[str, int]) -> None:
        """Alt ekranlardan donulunce ana panel sayaclarini yeniler."""
        self.backup_label.setText(self.backups.status())
        self.dashboard_summary = summary
        for key, card in self.stat_cards.items():
            card.value_label.setText(str(summary.get(key, 0)))

    def _hizli_arama_yap(self) -> None:
        query = self.quick_search.text().strip()
        if not query:
            self.statusBar().showMessage("Arama yapmak için bir ifade yazın.", 3000)
            self.quick_search.setFocus()
            return

        if not self.session_user.has_permission("book_search"):
            QMessageBox.warning(self, "Yetki Yok", "Arama yapma yetkiniz bulunmuyor.")
            return

        self.menu_selected.emit("quick_search:" + query)
