"""Ogrenci listeleme, arama ve kayit penceresi."""

import sqlite3
from .journal import audit
from kutuphane.ui.turkce import hata
from PySide6.QtCore import QDate, Qt, QTimer
from PySide6.QtWidgets import (
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from kutuphane.models import SessionUser
from kutuphane.services import (
    CatalogError,
    CatalogService,
    DataTransferError,
    DataTransferService,
)


class OgrenciFormDialog(QDialog):
    def __init__(self, student: dict | None = None) -> None:
        super().__init__()
        self.student = student or {}
        self.setWindowTitle("Öğrenci Düzenle" if student else "Yeni Öğrenci")
        self.setMinimumWidth(480)
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.number = QLineEdit(str(self.student.get("student_number", "")))
        self.first_name = QLineEdit(str(self.student.get("first_name", "")))
        self.last_name = QLineEdit(str(self.student.get("last_name", "")))
        self.class_level = QLineEdit(str(self.student.get("class_level", "")))
        self.branch = QLineEdit(str(self.student.get("branch", "")))
        self.phone = QLineEdit(str(self.student.get("phone") or ""))
        self.email = QLineEdit(str(self.student.get("email") or ""))
        self.registration_date = QDateEdit()
        self.registration_date.setCalendarPopup(True)
        self.registration_date.setDisplayFormat("dd.MM.yyyy")
        saved_date = QDate.fromString(
            str(self.student.get("registration_date", "")), "yyyy-MM-dd"
        )
        self.registration_date.setDate(saved_date if saved_date.isValid() else QDate.currentDate())

        fields = (
            ("Öğrenci numarası *:", self.number),
            ("Adı *:", self.first_name),
            ("Soyadı *:", self.last_name),
            ("Sınıfı *:", self.class_level),
            ("Şubesi *:", self.branch),
            ("Telefon:", self.phone),
            ("E-posta:", self.email),
            ("Kayıt tarihi:", self.registration_date),
        )
        for label, widget in fields:
            form.addRow(label, widget)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Kaydet")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Vazgeç")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def data(self) -> dict:
        return {
            "student_number": self.number.text(),
            "first_name": self.first_name.text(),
            "last_name": self.last_name.text(),
            "class_level": self.class_level.text(),
            "branch": self.branch.text(),
            "phone": self.phone.text(),
            "email": self.email.text(),
            "registration_date": self.registration_date.date().toString("yyyy-MM-dd"),
        }


class OgrencilerPenceresi(QDialog):
    def __init__(self, user: SessionUser, service: CatalogService) -> None:
        super().__init__()
        self.user = user
        self.service = service
        self.setWindowTitle("Öğrenci Kayıt Sistemi")
        self.resize(1080, 650)
        self.setMinimumSize(850, 540)
        self._build()
        self.refresh()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        title = QLabel("Öğrenci Kayıt Sistemi")
        title.setObjectName("pageTitle")

        search_row = QHBoxLayout()
        self.search_text = QLineEdit()
        self.search_text.setPlaceholderText(
            "Öğrenci numarası, ad, soyad, sınıf veya şube ile arayın..."
        )
        self.search_text.setClearButtonEnabled(True)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(180)
        self.search_timer.timeout.connect(self.refresh)
        self.search_text.textChanged.connect(self._queue_search)
        self.result_count = QLabel()
        search_button = QPushButton("Ara")
        search_button.setDefault(True)
        search_button.clicked.connect(self.refresh)
        search_row.addWidget(self.search_text, 1)
        search_row.addWidget(search_button)
        search_row.addWidget(self.result_count)

        self.table = QTableWidget()
        headers = (
            "Öğrenci No", "Adı", "Soyadı", "Sınıf", "Şube",
            "Telefon", "E-posta", "Kayıt Tarihi"
        )
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.doubleClicked.connect(self.edit_selected)

        actions = QHBoxLayout()
        add_button = QPushButton("Yeni Öğrenci")
        edit_button = QPushButton("Düzenle")
        delete_button = QPushButton("Seçilenleri Sil")
        delete_all_button = QPushButton("Tüm Öğrencileri Sil")
        delete_all_button.setObjectName("tehlikeliDugme")
        close_button = QPushButton("Kapat")
        close_button.setObjectName("ikincilDugme")
        add_button.clicked.connect(self.add_student)
        edit_button.clicked.connect(self.edit_selected)
        delete_button.clicked.connect(self.delete_selected)
        delete_all_button.clicked.connect(self.delete_all_students)
        close_button.clicked.connect(self.accept)

        for button in (add_button, edit_button):
            button.setEnabled(self.user.has_permission("catalog_edit"))
        for button in (delete_button, delete_all_button):
            button.setVisible(self.user.has_permission("*"))

        actions.addWidget(add_button)
        actions.addWidget(edit_button)
        actions.addWidget(delete_button)
        actions.addWidget(delete_all_button)
        actions.addStretch(1)
        actions.addWidget(close_button)

        layout.addWidget(title)
        layout.addLayout(search_row)
        layout.addWidget(self.table, 1)
        layout.addLayout(actions)

    def _queue_search(self):
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setEnabled(False)
        self.result_count.setText("Aranıyor…")
        self.search_timer.start()

    def refresh(self):
        self.search_timer.stop()
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setUpdatesEnabled(False)
        try:
            students = self.service.list_students(self.search_text.text())
            self._populate(students)
            self.result_count.setText(f"{len(students)} öğrenci")
            self.result_count.setToolTip("")
        except (sqlite3.Error, CatalogError) as exc:
            self.table.setRowCount(0)
            self.result_count.setText("Arama başarısız. Tekrar deneyin.")
            self.result_count.setToolTip(hata(exc))
        finally:
            self.table.setEnabled(True)
            self.table.setUpdatesEnabled(True)

    def _populate(self, students):
        self.table.setRowCount(len(students))
        for row_index, student in enumerate(students):
            values = (
                student["student_number"], student["first_name"], student["last_name"],
                student["class_level"], student["branch"], student["phone"] or "",
                student["email"] or "", student["registration_date"],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, student["id"])
                self.table.setItem(row_index, column, item)

    def selected_id(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Kayıt Seçin", "Önce bir öğrenci seçin.")
            return None
        return int(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))

    def add_student(self) -> None:
        if not self.user.has_permission("catalog_edit"):
            return
        dialog = OgrenciFormDialog()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.service.create_student(dialog.data())
            audit(self.user,"Öğrenci eklendi")
        except CatalogError as error:
            QMessageBox.warning(self, "Kayıt Hatası", str(error))
            return
        self.refresh()

    def edit_selected(self) -> None:
        if not self.user.has_permission("catalog_edit"):
            return
        student_id = self.selected_id()
        if student_id is None:
            return
        try:
            student = self.service.get_student(student_id)
        except CatalogError as error:
            QMessageBox.warning(self, "Kayıt Hatası", str(error))
            return
        dialog = OgrenciFormDialog(student)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.service.update_student(student_id, dialog.data())
            audit(self.user,"Öğrenci düzenlendi")
        except CatalogError as error:
            QMessageBox.warning(self, "Güncelleme Hatası", str(error))
            return
        self.refresh()

    def delete_selected(self) -> None:
        if not self.user.has_permission("*"):
            return
        student_ids = self.selected_ids()
        if not student_ids:
            QMessageBox.information(
                self, "Kayıt Seçin", "Silmek için bir veya daha fazla öğrenci seçin."
            )
            return
        answer = QMessageBox.question(
            self,
            "Seçili Öğrencileri Sil ve Anonimleştir",
            f"Seçili {len(student_ids)} öğrenciyi silmek istediğinizden emin misiniz?\n\n"
            "• Aktif ödünç kitabı varsa işlem yapılmaz.\n"
            "• Telefon, e-posta, ad, soyad ve öğrenci numarası anonimleştirilir.\n"
            "• Öğrenci aktif listelerden ve öğrenci sıralamalarından çıkarılır.\n"
            "• Eski ödünç/iade sayıları isimsiz olarak istatistiklerde korunur.\n\n"
            "Bu işlem geri alınamaz.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._bulk_delete(student_ids)

    def selected_ids(self) -> list[int]:
        rows = self.table.selectionModel().selectedRows(0)
        return [
            int(index.data(Qt.ItemDataRole.UserRole))
            for index in rows
            if index.data(Qt.ItemDataRole.UserRole) is not None
        ]

    def delete_all_students(self) -> None:
        if not self.user.has_permission("*"):
            return
        total = len(self.service.list_students())
        if total == 0:
            QMessageBox.information(self, "Öğrenci Yok", "Silinecek aktif öğrenci yok.")
            return
        first = QMessageBox.warning(
            self,
            "Tüm Öğrencileri Sil",
            f"Toplam {total} aktif öğrenci silinmek üzere seçildi.\n\n"
            "Aktif ödüncü bulunan öğrenciler korunacak, diğer öğrencilerin kişisel "
            "bilgileri anonimleştirilecektir.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if first != QMessageBox.StandardButton.Yes:
            return
        second = QMessageBox.question(
            self,
            "Son Onay",
            "Bu toplu işlemden önce otomatik yedek alınacaktır.\n\n"
            "Tüm uygun öğrencileri silmek için yeniden Evet'e basın.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if second == QMessageBox.StandardButton.Yes:
            self._bulk_delete(None)

    def _bulk_delete(self, student_ids: list[int] | None) -> None:
        if not self.user.has_permission("*"):
            return
        try:
            backup = DataTransferService(
                self.service.database_path
            ).backup_database()
            result = self.service.bulk_deactivate_students(student_ids)
            audit(self.user,f"Öğrenci silindi · {result['deleted']}")
        except (CatalogError, DataTransferError) as error:
            QMessageBox.warning(self, "Toplu Silme Hatası", str(error))
            return

        skipped = result["skipped_active_loans"]
        lines = [
            f"Silinen ve anonimleştirilen öğrenci: {result['deleted']}",
            f"Aktif ödünç nedeniyle atlanan öğrenci: {len(skipped)}",
        ]
        if result["not_found"]:
            lines.append(f"Artık aktif olmayan kayıt: {result['not_found']}")
        if skipped:
            names = [
                f"• {item['student_number']} - {item['name']}"
                for item in skipped[:12]
            ]
            if len(skipped) > 12:
                names.append(f"• ... ve {len(skipped) - 12} öğrenci daha")
            lines.extend(["", "Atlanan öğrenciler:", *names])
        lines.extend(["", "Otomatik yedek:", str(backup)])
        QMessageBox.information(self, "Toplu Silme Tamamlandı", "\n".join(lines))
        self.refresh()
