"""Kitap ve ogrencilerde ayni anda arama yapan pencere."""

from kutuphane.dewey import main_class
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from kutuphane.services import ReportService
from kutuphane.ui.odunc_pencereleri import configure_table


class AramaPenceresi(QDialog):
    def __init__(self, service: ReportService, initial_query: str = "") -> None:
        super().__init__()
        self.service = service
        self.setWindowTitle("Kitap ve Öğrenci Arama")
        self.resize(1050, 650)
        self._build(initial_query)
        if initial_query:
            self.search()

    def _build(self, initial_query: str) -> None:
        layout = QVBoxLayout(self)
        title = QLabel("Kitap ve Öğrenci Arama")
        title.setObjectName("pageTitle")

        search_row = QHBoxLayout()
        self.query = QLineEdit(initial_query)
        self.query.setPlaceholderText(
            "Kitap adı, yazar, raf, ISBN veya öğrenci numarası yazın..."
        )
        self.query.returnPressed.connect(self.search)
        button = QPushButton("Ara")
        button.clicked.connect(self.search)
        search_row.addWidget(self.query, 1)
        search_row.addWidget(button)

        self.result_label = QLabel("Arama yapmak için bir ifade yazın.")
        self.tabs = QTabWidget()

        self.books = QTableWidget()
        configure_table(
            self.books,
            ("Kitap No", "Kitap Adı", "Yazar", "ISBN", "Tür", "Raf", "Rafta / Toplam", "Rezerve", "Ödünçte"),
        )
        self.books.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.books.setColumnWidth(1, 280)
        self.books.setColumnWidth(2, 180)

        self.students = QTableWidget()
        configure_table(
            self.students,
            ("Öğrenci No", "Adı", "Soyadı", "Sınıf", "Şube", "Telefon", "E-posta"),
        )
        self.students.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.students.setColumnWidth(2, 150)

        book_tab = QWidget()
        book_layout = QVBoxLayout(book_tab)
        book_layout.addWidget(self.books)
        student_tab = QWidget()
        student_layout = QVBoxLayout(student_tab)
        student_layout.addWidget(self.students)
        self.tabs.addTab(book_tab, "Kitaplar (0)")
        self.tabs.addTab(student_tab, "Öğrenciler (0)")

        close = QPushButton("Kapat")
        close.setObjectName("ikincilDugme")
        close.clicked.connect(self.accept)

        layout.addWidget(title)
        layout.addLayout(search_row)
        layout.addWidget(self.result_label)
        layout.addWidget(self.tabs, 1)
        layout.addWidget(close)
        self.query.setFocus()

    def search(self) -> None:
        results = self.service.global_search(self.query.text())
        books = results["books"]
        students = results["students"]

        self.books.setUpdatesEnabled(False)
        self.books.setRowCount(len(books))
        for row_index, book in enumerate(books):
            values = (
                book["book_number"], book["title"], book["author"],
                book["isbn"] or "", main_class(book["category"]),
                book["shelf_number"] or "",
                f"{max(0,book['total_quantity']-book['reserved']-book['borrowed'])} / {book['total_quantity']}",
                book["reserved"],book["borrowed"],
            )
            for column, value in enumerate(values):
                self.books.setItem(row_index, column, QTableWidgetItem(str(value)))

        self.books.setUpdatesEnabled(True)
        self.students.setUpdatesEnabled(False)
        self.students.setRowCount(len(students))
        for row_index, student in enumerate(students):
            values = (
                student["student_number"], student["first_name"],
                student["last_name"], student["class_level"], student["branch"],
                student["phone"] or "", student["email"] or "",
            )
            for column, value in enumerate(values):
                self.students.setItem(row_index, column, QTableWidgetItem(str(value)))

        self.students.setUpdatesEnabled(True)
        total = len(books) + len(students)
        self.result_label.setText(f"Toplam {total} sonuç bulundu.")
        self.tabs.setTabText(0, f"Kitaplar ({len(books)})")
        self.tabs.setTabText(1, f"Öğrenciler ({len(students)})")
