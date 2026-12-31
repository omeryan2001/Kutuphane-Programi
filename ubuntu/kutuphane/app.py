"""Uygulamanin ana yoneticisi."""

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from kutuphane.database import dashboard_summary, initialize_database
from kutuphane.services import AuthService
from kutuphane.services import CatalogService, LoanService, ReportService
from kutuphane.ui.ana_panel import AnaPanel, MENU_ITEMS
from kutuphane.models.user import STUDENT, STUDENT_ROLE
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
from kutuphane.ui.stiller import UYGULAMA_STILI


class KutuphaneUygulamasi:
    """Pencerelerin yasam dongusunu yoneten ana sinif."""

    def __init__(self, qt_uygulamasi: QApplication) -> None:
        self.qt_uygulamasi = qt_uygulamasi
        self.ana_pencere: AnaPanel | None = None

    def baslat(self) -> bool:
        """Veritabanini hazirlar ve gecici baslangic penceresini acar."""
        from kutuphane.ui.turkce import kur, hata
        kur(self.qt_uygulamasi)
        self.qt_uygulamasi.setStyleSheet(UYGULAMA_STILI)

        try:
            initialize_database()
            summary = dashboard_summary()
        except Exception as error:
            QMessageBox.critical(
                None,
                "Veritabanı Hatası",
                "Veritabanı hazırlanamadı.\n\n" + hata(error),
            )
            self.qt_uygulamasi.quit()
            return False

        auth_service = AuthService()

        if not auth_service.users_exist():
            setup_dialog = IlkYoneticiDialog(auth_service)
            if setup_dialog.exec() != QDialog.DialogCode.Accepted:
                return False

        self.ana_pencere = AnaPanel(
            dashboard_summary=summary,
            session_user=STUDENT,
        )
        self.ana_pencere.switch_requested.connect(self._switch)
        self.ana_pencere.menu_selected.connect(self._menu_secildi)
        self.qt_uygulamasi.aboutToQuit.connect(self.ana_pencere.backup_on_exit)
        from kutuphane.ui.journal import IdleGuard,audit
        self.idle=IdleGuard(self.ana_pencere)
        self.qt_uygulamasi.aboutToQuit.connect(lambda: audit(self.ana_pencere.session_user,"Program kapatıldı") if self.ana_pencere.session_user.role=="admin" else None)
        self.ana_pencere.show()
        from kutuphane.services.cloud_catalog import start
        start()
        return True

    def _switch(self):
        from kutuphane.ui.journal import audit
        from time import time
        panel = self.ana_pencere
        panel.close_holds()
        if panel.session_user.role != STUDENT_ROLE:
            audit(panel.session_user,"Oturum kapatıldı")
            panel.change_session(STUDENT)
            return
        dialog = GirisDialog(AuthService())
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.session_user is not None:
            self.idle.last=time()
            panel.change_session(dialog.session_user)
            audit(dialog.session_user,"Oturum açıldı")

    def _menu_secildi(self, menu_key: str) -> None:
        if self.ana_pencere is None:
            return

        key = "search" if menu_key.startswith("quick_search:") else menu_key
        item = next((i for i in MENU_ITEMS if i.key == key), None)
        if not item or (item.permission and not self.ana_pencere.session_user.has_permission(item.permission)):
            return
        self.ana_pencere.close_holds()
        def show(dialog):
            dialog.setParent(self.ana_pencere,dialog.windowFlags())
            try:dialog.exec()
            finally:dialog.deleteLater()
        service = CatalogService()
        if menu_key == "books":
            show(KitaplarPenceresi(self.ana_pencere.session_user, service))
        elif menu_key == "students":
            show(OgrencilerPenceresi(self.ana_pencere.session_user, service))
        elif menu_key == "loan":
            show(OduncVermePenceresi(
                self.ana_pencere.session_user, LoanService()
            ))
        elif menu_key == "return":
            show(IadePenceresi(
                self.ana_pencere.session_user, LoanService()
            ))
        elif menu_key == "overdue":
            show(GecikenKitaplarPenceresi(LoanService()))
        elif menu_key == "search":
            show(AramaPenceresi(ReportService()))
        elif menu_key.startswith("quick_search:"):
            query = menu_key.split(":", 1)[1]
            show(AramaPenceresi(ReportService(), query))
        elif menu_key == "reports":
            show(RaporlarPenceresi(ReportService()))
        elif menu_key == "settings":
            show(AyarlarPenceresi(self.ana_pencere.session_user))

        else:
            QMessageBox.information(
                self.ana_pencere,
                "Geliştirme Devam Ediyor",
                "Bu ekran sonraki geliştirme aşamasında eklenecektir.",
            )

        self.ana_pencere.update_summary(dashboard_summary())
