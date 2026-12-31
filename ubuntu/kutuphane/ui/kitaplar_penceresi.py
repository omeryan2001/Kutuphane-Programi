"""Kitap listeleme, arama ve kayit penceresi."""

from .journal import audit
from kutuphane.dewey import main_class, CLASSES, EMPTY
import sqlite3
from kutuphane.services.book_removal import plan, apply_removal
from kutuphane.services.data_transfer_service import DataTransferError
from kutuphane.ui.turkce import hata
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
)

from kutuphane.models import SessionUser
from kutuphane.services import (
    CatalogError,
    CatalogService,
    InactiveBookNumberError,
)


class KitapFormDialog(QDialog):
    def __init__(self, book: dict | None = None) -> None:
        super().__init__()
        self.book = book or {}
        self.setWindowTitle("Kitap Düzenle" if book else "Yeni Kitap")
        self.setMinimumWidth(520)
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.book_number = QLineEdit(str(self.book.get("book_number", "")))
        self.title = QLineEdit(str(self.book.get("title", "")))
        self.author = QLineEdit(str(self.book.get("author", "")))
        self.publisher = QLineEdit(str(self.book.get("publisher") or ""))
        self.isbn = QLineEdit(str(self.book.get("isbn") or ""))
        self.category = QComboBox()
        self.category.addItems([EMPTY, *CLASSES])
        self.category.setCurrentText(main_class(self.book.get("category")))
        self.initial_class = self.category.currentText()
        if self.book.get("category"):
            self.category.setToolTip(str(self.book["category"]))
        self.year = QSpinBox()
        self.year.setRange(0, 9999)
        self.year.setSpecialValueText("Belirtilmedi")
        self.year.setValue(int(self.book.get("publication_year") or 0))
        self.shelf = QLineEdit(str(self.book.get("shelf_number") or ""))
        self.quantity = QSpinBox()
        self.quantity.setRange(1, 9999)
        self.quantity.setValue(int(self.book.get("total_quantity") or 1))
        self.description = QTextEdit(str(self.book.get("description") or ""))
        self.description.setMaximumHeight(85)

        fields = (
            ("Kitap numarası *:", self.book_number),
            ("Kitap adı *:", self.title),
            ("Yazar *:", self.author),
            ("Yayınevi:", self.publisher),
            ("ISBN:", self.isbn),
            ("Dewey sınıfı:", self.category),
            ("Basım yılı:", self.year),
            ("Raf numarası:", self.shelf),
            ("Adet:", self.quantity),
            ("Açıklama:", self.description),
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
            "book_number": self.book_number.text(),
            "title": self.title.text(),
            "author": self.author.text(),
            "publisher": self.publisher.text(),
            "isbn": self.isbn.text(),
            "category": ((self.book.get("category") or "") if self.category.currentText()==self.initial_class
                         else (self.category.currentText() if self.category.currentIndex()>0 else "")),
            "publication_year": self.year.value() or None,
            "shelf_number": self.shelf.text(),
            "total_quantity": self.quantity.value(),
            "description": self.description.toPlainText(),
        }


class KitaplarPenceresi(QDialog):
    def __init__(self, user: SessionUser, service: CatalogService) -> None:
        super().__init__()
        self.user = user
        self.service = service
        self.setWindowTitle("Kitap Kayıt Sistemi")
        self.resize(1180, 680)
        self.setMinimumSize(900, 560)
        self.books = []
        self._results_valid = False
        self._chosen_value = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        layout = QVBoxLayout(self)

        title = QLabel("Kitap Kayıt Sistemi")
        title.setObjectName("pageTitle")

        search_row = QHBoxLayout()
        self.search_field = QComboBox()
        self.search_field.addItem("Tüm alanlar", "all")
        self.search_field.addItem("Kitap adı", "title")
        self.search_field.addItem("Yazar", "author")
        self.search_field.addItem("ISBN", "isbn")
        self.search_field.addItem("Dewey sınıfı", "category")
        self.search_field.addItem("Raf numarası", "shelf_number")
        self.search_text = QLineEdit()
        self.search_text.setPlaceholderText("Kitap bilgisi veya raf kodu yazın (ör. A-1)...")
        self.search_value = QComboBox()
        self.search_value.setMinimumContentsLength(15)
        self.search_value.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.search_value.setMaximumWidth(240)
        self.search_value.setMaxVisibleItems(15)
        self.search_value.setVisible(False)
        self.search_value.currentIndexChanged.connect(self.value_changed)
        self.search_value.activated.connect(self.value_activated)
        self.search_text.textChanged.connect(self.text_changed)
        search_button = QPushButton("Ara")
        search_button.clicked.connect(self.refresh)
        search_row.addWidget(self.search_field)
        search_row.addWidget(self.search_value)
        search_row.addWidget(self.search_text, 1)
        search_row.addWidget(search_button)

        self.table = QTableWidget()
        headers = (
            "Kitap No", "Kitap Adı", "Yazar", "Yayınevi", "ISBN",
            "Dewey", "Yıl", "Raf", "Toplam", "Mevcut", "Durum"
        )
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setResizeContentsPrecision(200)
        self.table.doubleClicked.connect(self.edit_selected)

        actions = QHBoxLayout()
        add_button = QPushButton("Yeni Kitap")
        edit_button = QPushButton("Düzenle")
        delete_button = self.selected_button = QPushButton("Seçilenleri sil")
        self.filtered_button = QPushButton("Arama sonuçlarını sil")
        self.all_button = QPushButton("Tüm kitapları sil")
        self.filtered_button.clicked.connect(lambda: self.remove_scope("filtered"))
        self.all_button.clicked.connect(lambda: self.remove_scope("all"))
        self.count = QLabel()
        for btn in (delete_button, self.filtered_button, self.all_button):
            btn.setAutoDefault(False)
            btn.setObjectName("tehlikeliDugme")
        close_button = QPushButton("Kapat")
        close_button.setObjectName("ikincilDugme")
        add_button.clicked.connect(self.add_book)
        edit_button.clicked.connect(self.edit_selected)
        delete_button.clicked.connect(self.delete_selected)
        close_button.clicked.connect(self.accept)

        for button in (add_button, edit_button):
            button.setEnabled(self.user.has_permission("catalog_edit"))
        for button in (delete_button, self.filtered_button, self.all_button):
            button.setVisible(self.user.has_permission("*"))

        actions.addWidget(add_button)
        actions.addWidget(edit_button)
        bulk = QHBoxLayout()
        bulk.addWidget(self.count)
        bulk.addStretch()
        bulk.addWidget(delete_button)
        bulk.addWidget(self.filtered_button)
        bulk.addWidget(self.all_button)
        self.table.itemSelectionChanged.connect(self.selection_changed)
        self.search_field.currentIndexChanged.connect(self.filter_changed)
        actions.addStretch(1)
        actions.addWidget(close_button)

        layout.addWidget(title)
        layout.addLayout(search_row)
        layout.addWidget(self.table, 1)
        layout.addLayout(bulk)
        layout.addLayout(actions)

    def _reload_values(self) -> bool:
        field = self.search_field.currentData()
        try:
            values = self.service.filter_values(field) if field != "all" else []
        except (CatalogError, sqlite3.Error) as error:
            self._results_valid = False
            self.selection_changed()
            QMessageBox.warning(self, "Arama Hatası", hata(error))
            return False
        with QSignalBlocker(self.search_value):
            self.search_value.clear()
            self.search_value.addItem("Tümü / değer seçin", None)
            self.search_value.addItems(values)
            # addItems only fills labels; use labels directly in value_changed.
            if self._chosen_value is not None:
                index = self.search_value.findText(self._chosen_value)
                if index < 0:
                    self.search_value.addItem(self._chosen_value)
                    index = self.search_value.count() - 1
                self.search_value.setCurrentIndex(index)
        self.search_value.setVisible(field != "all")
        return True

    def filter_changed(self, _index: int) -> None:
        previous_choice = self._chosen_value
        self._chosen_value = None
        if previous_choice is not None:
            with QSignalBlocker(self.search_text):
                self.search_text.clear()
        if not self._reload_values():
            return
        if previous_choice is not None or self.search_text.text().strip() or not self._results_valid:
            self.refresh()
        else:
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
            self.selection_changed()

    def value_changed(self, index: int) -> None:
        # A real selectable value, e.g. A-1, should perform the search
        # exactly once, without relying on the Ara button.
        self._chosen_value = self.search_value.itemText(index) if index > 0 else None
        with QSignalBlocker(self.search_text):
            self.search_text.setText(self._chosen_value or "")
        self.refresh()

    def value_activated(self, index: int) -> None:
        if index == 0 and self.search_text.text():
            self.value_changed(index)

    def text_changed(self, _text: str) -> None:
        self._chosen_value = None
        with QSignalBlocker(self.search_value):
            self.search_value.setCurrentIndex(0)
        self.refresh()

    def refresh(self) -> None:
        try:
            args = (self.search_text.text(), self.search_field.currentData())
            books = (self.service.list_books(*args, exact=True) if self._chosen_value is not None
                     else self.service.list_books(*args))
        except (CatalogError, sqlite3.Error) as error:
            self._results_valid = False
            self.selection_changed()
            QMessageBox.warning(self, "Arama Hatası", hata(error))
            return

        self._results_valid = True
        if books == self.books and self.table.rowCount() == len(books):
            self.table.clearSelection()
            self.selection_changed()
            return

        # Replacing each item of a populated QTableWidget with ResizeToContents
        # active is very slow for large catalogs. Reset once and lay out once.
        header = self.table.horizontalHeader()
        self.table.setUpdatesEnabled(False)
        table_blocker = QSignalBlocker(self.table)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        try:
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
            self.table.setRowCount(0)
            self.table.setRowCount(len(books))
            for row_index, book in enumerate(books):
                values = (
                    book["book_number"], book["title"], book["author"],
                    book["publisher"] or "", book["isbn"] or "",
                    main_class(book["category"]), book["publication_year"] or "",
                    book["shelf_number"] or "", book["total_quantity"],
                    book["available_quantity"],
                    "Kütüphanede" if book["available_quantity"] > 0 else "Ödünçte",
                )
                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    if column == 0:
                        item.setData(Qt.ItemDataRole.UserRole, book["id"])
                    self.table.setItem(row_index, column, item)
            self.books = books
        finally:
            header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            table_blocker.unblock()
            self.table.setUpdatesEnabled(True)
        self.selection_changed()

    def selected_id(self) -> int | None:
        if not self._results_valid:
            return None
        selected = self.table.selectionModel().selectedRows()
        if len(selected)!=1:
            QMessageBox.information(self, "Kayıt Seçin", "Düzenlemek için tek kitap seçin.")
            return None
        row = selected[0].row()
        if row < 0:
            QMessageBox.information(self, "Kayıt Seçin", "Önce bir kitap seçin.")
            return None
        return int(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))

    def add_book(self) -> None:
        if not self.user.has_permission("catalog_edit"):
            return
        dialog = KitapFormDialog()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.service.create_book(dialog.data())
            audit(self.user,"Kitap eklendi")
        except InactiveBookNumberError:
            if not self.user.has_permission("*"):
                QMessageBox.warning(self, "Kitap numarası", "Silinmiş kaydı açmak için yöneticiye başvurun.")
                return
            answer = QMessageBox.question(
                self,
                "Silinmiş Kitap Numarası",
                "Bu kitap numarası daha önce silinmiş bir kayıtta kullanılmış.\n\n"
                "Eski kayıt yeniden etkinleştirilip yeni bilgilerle güncellensin mi?\n\n"
                "Geçmiş ödünç ve iade kayıtları korunacaktır.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            try:
                self.service.create_book(dialog.data(), reactivate=True)
                audit(self.user,"Kitap yeniden etkinleştirildi")
            except CatalogError as error:
                QMessageBox.warning(self, "Kayıt Hatası", str(error))
                return
            QMessageBox.information(
                self,
                "Kitap Yeniden Etkinleştirildi",
                "Silinmiş kitap kaydı yeni bilgilerle yeniden etkinleştirildi.",
            )
        except CatalogError as error:
            QMessageBox.warning(self, "Kayıt Hatası", str(error))
            return
        self._reload_values()
        self.refresh()

    def edit_selected(self) -> None:
        if not self.user.has_permission("catalog_edit"):
            return
        book_id = self.selected_id()
        if book_id is None:
            return
        try:
            book = self.service.get_book(book_id)
        except CatalogError as error:
            QMessageBox.warning(self, "Kayıt Hatası", str(error))
            return
        dialog = KitapFormDialog(book)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.service.update_book(book_id, dialog.data())
            audit(self.user,"Kitap düzenlendi")
        except CatalogError as error:
            QMessageBox.warning(self, "Güncelleme Hatası", str(error))
            return
        self._reload_values()
        self.refresh()

    def selection_changed(self):
        n = len(self.table.selectionModel().selectedRows())
        total = self.table.rowCount()
        filtered = bool(self.search_text.text().strip())
        manager = self.user.has_permission("*") and self._results_valid
        self.count.setText(f"{total} kayıt · {n} seçili")
        self.selected_button.setEnabled(manager and n > 0)
        self.filtered_button.setEnabled(manager and filtered and total > 0)
        self.all_button.setEnabled(manager and not filtered and total > 0)
        self.all_button.setToolTip("Tüm kataloğu silmek için önce aramayı temizleyin." if filtered else "")

    def delete_selected(self):
        self.remove_scope("selected")

    def remove_scope(self, scope):
        if not self._results_valid or not self.user.has_permission("*"):
            return
        query = self.search_text.text().strip()
        if scope == "selected":
            books = [self.books[i.row()] for i in self.table.selectionModel().selectedRows()]
            label = "Seçilen kitaplar"
        elif scope == "filtered" and query:
            books = list(self.books)
            label = f"Arama sonuçları ({self.search_field.currentText()} • {query[:80]})"
        elif scope == "all" and not query:
            books = list(self.books)
            label = "TÜM AKTİF KİTAPLAR"
        else:
            return
        if not books:
            return
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        try:
            approved = plan(self.service.database_path, self.user, books)
            eligible, protected = approved
            if not eligible:
                QMessageBox.information(self, "Kayıtlar korundu",
                    "Tüm kayıtlar ödünçte veya adetleri eksik. Hiçbir kitap silinmedi.")
                return
            examples = "\n".join(f"• {b['book_number']} — {b['title'][:60]}" for b in eligible[:5])
            if len(eligible)>5:
                examples += f"\n… ve {len(eligible)-5} kayıt daha"
            summary = (f"{label}\nKapsam: {len(books)} kayıt\n"
                       f"Silinecek: {len(eligible)} kayıt ({sum(b['total_quantity'] for b in eligible)} nüsha)\n"
                       f"Korunacak: {len(protected)} kayıt (ödünçte veya eksik)")
            if QMessageBox.question(self,"Kitapları sil • 1/2",
                    summary+"\n\n"+examples+"\n\nDevam edilsin mi?",yes|no,no)!=yes:
                return
            if QMessageBox.question(self,"Son onay • 2/2",summary+
                    "\n\nÖnce yedek alınacak. Kitaplar aktif listeden kaldırılacak. "
                    "Ödünç ve iade geçmişi korunacak.\nSilme işlemini onaylıyor musunuz?",yes|no,no)!=yes:
                return
            backup=apply_removal(self.service.database_path,self.user,books,approved)
            audit(self.user,f"Kitap silindi · {len(eligible)}")
        except (CatalogError,DataTransferError,sqlite3.Error,OSError) as exc:
            QMessageBox.warning(self,"Silme işlemi durduruldu",hata(exc))
            self.refresh()
            return
        self._reload_values()
        self.refresh()
        QMessageBox.information(self,"İşlem tamamlandı",
            f"Silinen kayıt: {len(eligible)}\nKorunan kayıt: {len(protected)}\nYedek dosyası:\n{backup}")
