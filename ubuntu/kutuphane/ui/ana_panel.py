from kutuphane import brand
"""Uygulamanin ana kontrol paneli."""

from dataclasses import dataclass
from datetime import date
from PySide6.QtCore import QTimer, QSize, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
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
from kutuphane.models.user import ADMIN_ROLE, STUDENT_ROLE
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
    MenuItem("settings", "Ayarlar", "Kategoriler, PDF ve yedekleme.", "Y", "category_view"),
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

        self.description = description = QLabel(item.description)
        description.setObjectName("menuDescription")
        description.setWordWrap(True)
        description.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        for widget in (symbol, title):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout.addLayout(top_layout)
        layout.addWidget(description)


    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not hasattr(self,"description"):return
        h=event.size().height()
        compact=h<81
        self.description.setVisible(not compact)
        margin=4 if h<100 else 12
        self.layout().setContentsMargins(14,margin,14,margin)
        self.layout().setSpacing(3)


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
    switch_requested = Signal()

    def __init__(
        self,
        session_user: SessionUser,
        dashboard_summary: dict[str, int],
    ) -> None:
        super().__init__()
        self.session_user = session_user
        self.dashboard_summary = dashboard_summary
        self.stat_cards: dict[str, StatCard] = {}
        self.setWindowTitle(brand.NAME)
        self.resize(1180, 790)
        self.setMinimumSize(940, 680)
        self._arayuzu_hazirla()
        self.cloud_label=QLabel()
        self.statusBar().addWidget(self.cloud_label)
        from .hold_status import HoldStatus
        self.hold_status=HoldStatus(self)
        self.hold_status.updated.connect(self.show_hold_count)
        self.holds_window=None
        self.catalog_clock=QTimer(self)
        self.catalog_clock.timeout.connect(self.catalog_status)
        self.catalog_clock.start(2000)
        self.draw_counts()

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
        row=QHBoxLayout()
        row.addWidget(menu_title)
        row.addSpacing(12)
        self.catalog_link=QPushButton("Web Kitap Listesi")
        self.catalog_link.setIcon(QIcon(str(brand.LOGO)))
        self.catalog_link.setIconSize(QSize(31,31))
        self.catalog_link.setCursor(Qt.PointingHandCursor)
        self.catalog_link.setToolTip("Web Kitap Listesi’ni tarayıcıda aç")
        self.catalog_link.setStyleSheet("""
          QPushButton{background:#0d443c;color:white;border:1px solid #0d443c;border-radius:8px;padding:2px 14px 2px 6px;font-size:15px;font-weight:600;}
          QPushButton:hover{background:#175e54;}
          QPushButton:focus{border:2px solid #e0a63d;}
          QPushButton:pressed{background:#07342f;}
        """)
        self.catalog_link.clicked.connect(self.open_catalog)
        row.addWidget(self.catalog_link)
        row.addStretch()
        self.reserve=QPushButton("Rezervasyonlar")
        self.reserve.setMinimumHeight(34)
        self.reserve.setMinimumWidth(244)
        self.reserve.setCheckable(True)
        self.reserve.setStyleSheet("QPushButton{padding:5px 14px;} QPushButton:checked{color:#ad1526;background:#fff1f2;border:1px solid #e2a1ab;border-radius:8px;font-weight:bold;}")
        self.reserve.clicked.connect(self.show_holds)
        row.addWidget(self.reserve)
        root.addLayout(row)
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
        self.catalog_clock.stop()
        self.hold_status.timer.stop()
        self.backup_timer.stop()
        try:
            self.backups.save("kapanis")
        except DataTransferError as exc:
            QMessageBox.warning(None, "Kapanış yedeği alınamadı", str(exc))

    def _account_label(self):
        if self.session_user.role == STUDENT_ROLE:
            self.current_mode.setText("Öğrenci modu")
            self.account.setText("Yönetici moduna geçiş")
            self.account.setToolTip("Kullanıcı adı ve parola ile giriş yap")
        else:
            mode = "Yönetici modu" if self.session_user.role == ADMIN_ROLE else "Kütüphane görevlisi modu"
            self.current_mode.setText(mode)
            self.account.setText("Öğrenci moduna geçiş")
            self.account.setToolTip("Oturumu kapat ve öğrenci moduna dön")

    def _update_signature(self):
        self.signature.setTextFormat(Qt.TextFormat.PlainText)
        self.signature.setText(brand.CONTACT)

    def change_session(self, user):
        self.close_holds()
        self.session_user = user
        self._update_signature()
        self._account_label()
        self.quick_search.clear()
        self.statusBar().clearMessage()
        for button in self.findChildren(MenuButton):
            allowed = not button.item.permission or user.has_permission(button.item.permission)
            button.setEnabled(allowed)
            button.setToolTip("" if allowed else "Bu işlem için yetkiniz yok.")

    def _ust_bolum(self) -> QHBoxLayout:
        layout = QHBoxLayout()

        logo = QLabel()
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(64, 76)
        logo_pixmap = QPixmap(
            str(brand.LOGO)
        )
        if not logo_pixmap.isNull():
            logo.setPixmap(
                logo_pixmap.scaled(
                    58,
                    72,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

        titles = QVBoxLayout()
        school = QLabel(brand.SCHOOL)
        school.setObjectName("dashboardSchool")
        club = QLabel(brand.NAME)
        club.setObjectName("dashboardClub")
        titles.addWidget(school)
        titles.addWidget(club)

        self.current_mode = QLabel()
        self.current_mode.setStyleSheet("color:#15395e; font-size:15px; font-weight:600;")
        self.account = QPushButton()
        self.account.setObjectName("accountSwitch")
        self.account.setCursor(Qt.CursorShape.PointingHandCursor)
        self.account.setStyleSheet("""
            QPushButton#accountSwitch { background:white; color:#15395e; border:1px solid #c8d8e7;
                font-size:15px; font-weight:600; border-radius:12px; padding:12px 20px; }
            QPushButton#accountSwitch:hover, QPushButton#accountSwitch:focus {
                background:#e4effa; border-color:#3976ad; }
        """)
        self.account.clicked.connect(self.switch_requested.emit)
        self._account_label()

        layout.addWidget(logo)
        layout.addSpacing(10)
        layout.addLayout(titles)
        photo = QLabel()
        photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        campus = QPixmap(str(brand.PHOTO))
        if not campus.isNull():
            photo.setPixmap(campus.scaledToHeight(90, Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(photo, 1)
        layout.addWidget(self.current_mode)
        layout.addSpacing(10)
        layout.addWidget(self.account)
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

        self.signature = signature = QLabel()
        self._update_signature()
        signature.setObjectName("signature")
        signature.setAlignment(Qt.AlignmentFlag.AlignCenter)
        signature.setStyleSheet("font-size: 15px;")
        grid.addWidget(signature, 3, 1, 1, 2)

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
        self.draw_counts()

    def open_catalog(self):
        if not brand.SITE:
            QMessageBox.information(self,"Katalog","Önce kurum ayarlarında site adresini belirleyin.")
            return
        address=brand.SITE+"/kutuphane"
        if not QDesktopServices.openUrl(QUrl(address)):
            QMessageBox.warning(self,"Web Kitap Listesi","Tarayıcı açılamadı. Adresi tarayıcınıza kopyalayın.\n"+address)

    def show_hold_count(self,count,summary):
        self.reserve.setText(f"Rezervasyonlar  •  {count} bekliyor" if count else "Rezervasyonlar")
        self.reserve.setChecked(bool(count))
        if summary:
            self.dashboard_summary=summary
            for key,card in self.stat_cards.items():
                card.value_label.setText(str(summary.get(key,0)))

    def close_holds(self):
        if self.holds_window is not None:self.holds_window.close()

    def holds_finished(self):
        self.holds_window=None
        self.hold_status.request(True)

    def show_holds(self):
        from .desk import Holds
        self.reserve.setChecked(bool(self.hold_status.count))
        if self.holds_window is None:
            self.holds_window=Holds(self.session_user,self)
            self.holds_window.setAttribute(Qt.WA_DeleteOnClose)
            self.holds_window.finished.connect(self.holds_finished)
        self.holds_window.showNormal()
        self.holds_window.raise_()
        self.holds_window.activateWindow()

    def catalog_status(self):
        self.hold_status.request()
        from kutuphane.services import cloud_catalog as cloud
        if self.transition_due:return
        try:
            state=cloud.read(cloud.STATE) if cloud.KEY.is_file() else "Anahtar kayıtlı değil"
            if not cloud.minutes():state="Otomatik gönderim kapalı"
        except OSError:
            state="Ayarlar okunamadı"
        self.cloud_label.setText("Ubuntu · Yerel kayıt    |    Web · "+(state or "Kontrol bekleniyor"))

    def draw_counts(self):
        from kutuphane.services.local_transition import required
        self.hold_status.request(True)
        summary=self.dashboard_summary
        self.transition_due=required()
        if self.transition_due:self.cloud_label.setText("Eski ödünçleri kontrol edin · Yönetici → Ayarlar → Web")
        else:self.catalog_status()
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
