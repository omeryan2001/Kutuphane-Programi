"""Uygulamanin ana yoneticisi."""

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from kutuphane.database import dashboard_summary, initialize_database
from kutuphane.services import AuthService
from kutuphane.services import CatalogService, LoanService, ReportService
from kutuphane.ui.ana_panel import AnaPanel
from kutuphane.ui.giris_dialog import GirisDialog
from kutuphane.ui.ilk_yonetici_dialog import IlkYoneticiDialog
from kutuphane.ui.kitaplar_penceresi import KitaplarPenceresi
from kutuphane.ui.ogrenciler_penceresi import OgrencilerPenceresi
from kutuphane.ui.odunc_pencereleri import (
    GecikenKitaplarPenceresi,
    IadePenceresi,
    OduncVermePenceresi,
)
from kutuphane.ui.arama_penceresi import AramaPenceresi
from kutuphane.ui.raporlar_penceresi import RaporlarPenceresi
from kutuphane.ui.ayarlar_penceresi import AyarlarPenceresi
from kutuphane.ui.ai_asistan_penceresi import AIAsistanPenceresi
from kutuphane.ui.stiller import UYGULAMA_STILI


class KutuphaneUygulamasi:
    """Pencerelerin yasam dongusunu yoneten ana sinif."""

    def __init__(self, qt_uygulamasi: QApplication) -> None:
        self.qt_uygulamasi = qt_uygulamasi
        self.ana_pencere: AnaPanel | None = None

    def baslat(self) -> bool:
        """Veritabanini hazirlar ve gecici baslangic penceresini acar."""
        self.qt_uygulamasi.setStyleSheet(UYGULAMA_STILI)

        try:
            initialize_database()
            summary = dashboard_summary()
        except Exception as error:
            QMessageBox.critical(
                None,
                "Veritabani Hatasi",
                "SQLite veritabani hazirlanamadi.\n\n" + str(error),
            )
            self.qt_uygulamasi.quit()
            return False

        auth_service = AuthService()

        if not auth_service.users_exist():
            setup_dialog = IlkYoneticiDialog(auth_service)
            if setup_dialog.exec() != QDialog.DialogCode.Accepted:
                return False

        login_dialog = GirisDialog(auth_service)
        if login_dialog.exec() != QDialog.DialogCode.Accepted:
            return False

        session_user = login_dialog.session_user
        if session_user is None:
            return False

        self.ana_pencere = AnaPanel(
            dashboard_summary=summary,
            session_user=session_user,
        )
        self.ana_pencere.menu_selected.connect(self._menu_secildi)
        self.qt_uygulamasi.aboutToQuit.connect(self.ana_pencere.backup_on_exit)
        self.ana_pencere.show()
        return True

    def _menu_secildi(self, menu_key: str) -> None:
        if self.ana_pencere is None:
            return

        service = CatalogService()
        if menu_key == "books":
            KitaplarPenceresi(self.ana_pencere.session_user, service).exec()
        elif menu_key == "students":
            OgrencilerPenceresi(self.ana_pencere.session_user, service).exec()
        elif menu_key == "loan":
            OduncVermePenceresi(
                self.ana_pencere.session_user, LoanService()
            ).exec()
        elif menu_key == "return":
            IadePenceresi(
                self.ana_pencere.session_user, LoanService()
            ).exec()
        elif menu_key == "overdue":
            GecikenKitaplarPenceresi(LoanService()).exec()
        elif menu_key == "search":
            AramaPenceresi(ReportService()).exec()
        elif menu_key.startswith("quick_search:"):
            query = menu_key.split(":", 1)[1]
            AramaPenceresi(ReportService(), query).exec()
        elif menu_key == "reports":
            RaporlarPenceresi(ReportService()).exec()
        elif menu_key == "ai_assistant":
            AIAsistanPenceresi(parent=self.ana_pencere).exec()
        elif menu_key == "settings":
            AyarlarPenceresi(self.ana_pencere.session_user).exec()
        else:
            QMessageBox.information(
                self.ana_pencere,
                "Geliştirme Devam Ediyor",
                "Bu ekran sonraki geliştirme aşamasında eklenecektir.",
            )

        self.ana_pencere.update_summary(dashboard_summary())
