"""Odunc verme, iade ve geciken kitap pencereleri."""

from .journal import audit
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
)

from kutuphane.models import SessionUser
from kutuphane.services import LoanError, LoanService


def configure_table(table: QTableWidget, headers: tuple[str, ...]) -> None:
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)


def shelf_text(value):
    code = (value or "").strip()
    return code if code and code.lower() != "none" else "Belirtilmemiş"


class OduncVermePenceresi(QDialog):
    def __init__(self, user: SessionUser, service: LoanService) -> None:
        super().__init__()
        self.user = user
        self.service = service
        self.setWindowTitle("Kitap Ödünç Verme")
        self.setMinimumSize(680, 500)
        self._build()
        self._load_students()
        self._load_books()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        title = QLabel("Kitap Ödünç Verme")
        title.setObjectName("pageTitle")
        info = QLabel(
            "Öğrenciyi ve kütüphanede mevcut olan kitabı seçerek ödünç kaydı oluşturun."
        )
        info.setWordWrap(True)

        self.student_search = QLineEdit()
        self.student_search.setPlaceholderText("Öğrenci numarası veya adı ile filtrele...")
        self.student_search.textChanged.connect(self._load_students)
        self.student_combo = QComboBox()

        self.book_search = QLineEdit()
        self.book_search.setPlaceholderText("Kitap numarası, adı, yazarı, raf veya ISBN ile filtrele...")
        self.book_search.textChanged.connect(self._load_books)
        self.book_combo = QComboBox()
        self.book_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.location = QLabel()
        self.location.setTextFormat(Qt.TextFormat.PlainText)
        self.location.setWordWrap(True)
        self.location.setStyleSheet("font-weight: bold; color: #154b49; background: #e4f4f0; padding: 8px; border-radius: 6px")
        self.choices = {}
        self.book_combo.currentIndexChanged.connect(self._location)

        self.loan_date = QDateEdit(QDate.currentDate())
        self.loan_date.setCalendarPopup(True)
        self.loan_date.setMaximumDate(QDate.currentDate())
        self.loan_date.setDisplayFormat("dd.MM.yyyy")
        self.loan_date.dateChanged.connect(self._update_due_date)

        self.due_date = QDateEdit(
            QDate.currentDate().addDays(self.service.default_loan_days())
        )
        self.due_date.setCalendarPopup(True)
        self.due_date.setDisplayFormat("dd.MM.yyyy")

        self.notes = QTextEdit()
        self.notes.setMaximumHeight(80)

        form = QFormLayout()
        form.addRow("Öğrenci ara:", self.student_search)
        form.addRow("Öğrenci *:", self.student_combo)
        form.addRow("Kitap ara:", self.book_search)
        form.addRow("Kitap *:", self.book_combo)
        form.addRow("Kitap konumu", self.location)
        form.addRow("Veriliş tarihi:", self.loan_date)
        form.addRow("Son teslim tarihi:", self.due_date)
        form.addRow("Açıklama:", self.notes)

        buttons = QHBoxLayout()
        save = QPushButton("Ödünç Ver")
        close = QPushButton("Kapat")
        close.setObjectName("ikincilDugme")
        save.clicked.connect(self._save)
        close.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(save)
        buttons.addWidget(close)

        layout.addWidget(title)
        layout.addWidget(info)
        layout.addLayout(form)
        layout.addStretch(1)
        layout.addLayout(buttons)

    def _load_students(self) -> None:
        current = self.student_combo.currentData() if self.student_combo.count() else None
        self.student_combo.clear()
        for student in self.service.list_student_choices(self.student_search.text()):
            text = (
                f"{student['student_number']} - {student['first_name']} "
                f"{student['last_name']} ({student['class_level']}/{student['branch']})"
            )
            self.student_combo.addItem(text, student["id"])
        if current is not None:
            index = self.student_combo.findData(current)
            if index >= 0:
                self.student_combo.setCurrentIndex(index)

    def _load_books(self) -> None:
        current = self.book_combo.currentData() if self.book_combo.count() else None
        self.choices.clear()
        self.book_combo.clear()
        for book in self.service.list_book_choices(self.book_search.text()):
            text = (
                f"{book['book_number']} - {book['title']} / {book['author']} "
                f"(Mevcut: {book['available_quantity']})"
            )
            self.choices[book["id"]] = book
            self.book_combo.addItem(text, book["id"])
        if current is not None:
            index = self.book_combo.findData(current)
            if index >= 0:
                self.book_combo.setCurrentIndex(index)

        self._location()

    def _location(self):
        book = self.choices.get(self.book_combo.currentData())
        if not book:
            self.location.setText("Eşleşen mevcut kitap yok.")
            return
        self.location.setText(f"Raf: {shelf_text(book['shelf_number'])}    •    Mevcut: {book['available_quantity']}")

    def _update_due_date(self) -> None:
        self.due_date.setDate(
            self.loan_date.date().addDays(self.service.default_loan_days())
        )

    def _save(self) -> None:
        if self.student_combo.currentData() is None or self.book_combo.currentData() is None:
            QMessageBox.warning(self, "Eksik Bilgi", "Öğrenci ve kitap seçmelisiniz.")
            return
        try:
            self.service.create_loan(
                student_id=int(self.student_combo.currentData()),
                book_id=int(self.book_combo.currentData()),
                loan_date=self.loan_date.date().toPython(),
                due_date=self.due_date.date().toPython(),
                user=self.user,
                notes=self.notes.toPlainText(),
            )
        except LoanError as error:
            QMessageBox.warning(self, "Ödünç Verilemedi", str(error))
            return

        QMessageBox.information(self, "İşlem Başarılı", "Kitap ödünç verildi.")
        audit(self.user,"Yerel ödünç verildi")
        self.notes.clear()
        self._load_books()


class IadePenceresi(QDialog):
    def __init__(self, user: SessionUser, service: LoanService) -> None:
        super().__init__()
        self.user = user
        self.service = service
        self.setWindowTitle("Kitap İade")
        self.resize(1050, 610)
        self._build()
        self.refresh()


    def _build(self) -> None:
        layout = QVBoxLayout(self)
        title = QLabel("Kitap İade")
        title.setObjectName("pageTitle")

        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Öğrenci, kitap veya raf koduyla arayın...")
        self.search.textChanged.connect(self.refresh)
        search_row.addWidget(self.search)

        self.table = QTableWidget()
        headers = (
            "Öğrenci No", "Öğrenci", "Sınıf", "Kitap No",
            "Kitap", "Raf", "Veriliş", "Son Teslim"
        )
        configure_table(self.table, headers)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)

        bottom = QHBoxLayout()
        bottom.addWidget(QLabel("İade tarihi:"))
        self.return_date = QDateEdit(QDate.currentDate())
        self.return_date.setCalendarPopup(True)
        self.return_date.setDisplayFormat("dd.MM.yyyy")
        bottom.addWidget(self.return_date)
        bottom.addStretch(1)
        self.return_button = return_button = QPushButton("Seçili Kitabı İade Al")
        close = QPushButton("Kapat")
        close.setObjectName("ikincilDugme")
        return_button.clicked.connect(self._return_selected)
        close.clicked.connect(self.accept)
        bottom.addWidget(return_button)
        bottom.addWidget(close)

        layout.addWidget(title)
        layout.addLayout(search_row)
        layout.addWidget(self.table, 1)
        layout.addLayout(bottom)

    def refresh(self) -> None:
        row=self.table.currentRow()
        selected=self.table.item(row,0).data(Qt.UserRole) if row>=0 and self.table.item(row,0) else None
        loans = self.service.list_active_loans(self.search.text())
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(loans))
        for row_index, loan in enumerate(loans):
            values = (
                loan["student_number"],
                f"{loan['first_name']} {loan['last_name']}",
                f"{loan['class_level']}/{loan['branch']}",
                loan["book_number"], loan["book_title"], shelf_text(loan["shelf_number"]),
                loan["loan_date"], loan["due_date"],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, loan["id"])
                self.table.setItem(row_index, column, item)

            if selected==loan["id"]:self.table.selectRow(row_index)

    def _return_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Kayıt Seçin", "İade edilecek kitabı seçin.")
            return
        raw=self.table.item(row,0).data(Qt.UserRole)
        loan_id=int(raw)
        try:
            overdue, title, shelf = self.service.return_with_location(
                loan_id,
                self.return_date.date().toPython(),
                self.user,
            )
        except LoanError as error:
            QMessageBox.warning(self, "İade Hatası", str(error))
            return

        message = f"Kitap iade alındı.\n{title}\n\nYerleştirileceği raf: {shelf_text(shelf)}"
        audit(self.user,"Yerel iade alındı")
        if overdue:
            message += f"\nKitap {overdue} gün gecikmiş."
        QMessageBox.information(self, "İade Tamamlandı", message)
        self.refresh()


class GecikenKitaplarPenceresi(QDialog):
    def __init__(self, service: LoanService) -> None:
        super().__init__()
        self.service = service
        self.setWindowTitle("Geciken Kitaplar")
        self.resize(1050, 600)
        self._build()
        self.refresh()


    def _build(self) -> None:
        layout = QVBoxLayout(self)
        title = QLabel("Geciken Kitaplar")
        title.setObjectName("pageTitle")
        self.count_label = QLabel()

        self.table = QTableWidget()
        headers = (
            "Öğrenci No", "Öğrenci", "Sınıf", "Kitap No",
            "Kitap", "Raf", "Veriliş", "Son Teslim", "Gecikme"
        )
        configure_table(self.table, headers)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)

        close = QPushButton("Kapat")
        close.setObjectName("ikincilDugme")
        close.clicked.connect(self.accept)

        layout.addWidget(title)
        layout.addWidget(self.count_label)
        layout.addWidget(self.table, 1)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)

    def refresh(self) -> None:
        loans = self.service.list_overdue_loans()
        self.count_label.setText(f"Toplam geciken kitap: {len(loans)}")
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(loans))
        for row_index, loan in enumerate(loans):
            values = (
                loan["student_number"],
                f"{loan['first_name']} {loan['last_name']}",
                f"{loan['class_level']}/{loan['branch']}",
                loan["book_number"], loan["book_title"], shelf_text(loan["shelf_number"]), loan["loan_date"],
                loan["due_date"], f"{loan['overdue_days']} gün",
            )
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(str(value)))
