"""Istatistikler, siralamalar ve aylik odunc grafigi."""

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from kutuphane.services import ReportService
from kutuphane.ui.ana_panel import StatCard
from kutuphane.ui.odunc_pencereleri import configure_table


class RaporlarPenceresi(QDialog):
    def __init__(self, service: ReportService) -> None:
        super().__init__()
        self.service = service
        self.setWindowTitle("Raporlar ve İstatistikler")
        self.resize(1120, 720)
        self.setMinimumSize(900, 620)
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        title = QLabel("Raporlar ve İstatistikler")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        layout.addLayout(self._summary_cards())

        tabs = QTabWidget()
        tabs.addTab(self._monthly_chart_tab(), "Aylık Ödünç Grafiği")
        tabs.addTab(self._most_read_tab(), "En Çok Okunan Kitaplar")
        tabs.addTab(self._top_students_tab(), "En Fazla Kitap Alan Öğrenciler")
        layout.addWidget(tabs, 1)

        close = QPushButton("Kapat")
        close.setObjectName("ikincilDugme")
        close.clicked.connect(self.accept)
        layout.addWidget(close)

    def _summary_cards(self) -> QHBoxLayout:
        summary = self.service.summary()
        layout = QHBoxLayout()
        values = (
            ("Toplam Kitap", summary["total_books"], "#315986"),
            ("Toplam Öğrenci", summary["total_students"], "#287271"),
            ("Ödünç Verilen", summary["active_loans"], "#B7791F"),
            ("Kütüphanede", summary["available_books"], "#2F855A"),
            ("Geciken", summary["overdue_loans"], "#C53030"),
        )
        for label, value, color in values:
            layout.addWidget(StatCard(label, value, color))
        return layout

    def _monthly_chart_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        data = self.service.monthly_loan_counts(12)

        figure = Figure(figsize=(9, 4), tight_layout=True)
        canvas = FigureCanvasQTAgg(figure)
        axes = figure.add_subplot(111)
        months = [item["month"] for item in data]
        counts = [item["loan_count"] for item in data]
        axes.bar(months, counts, color="#315986")
        axes.set_title("Son 12 Ayda Ödünç Verilen Kitap Sayısı")
        axes.set_ylabel("Ödünç Sayısı")
        axes.tick_params(axis="x", rotation=45)
        axes.grid(axis="y", alpha=0.2)
        layout.addWidget(canvas)
        return widget

    def _most_read_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        table = QTableWidget()
        configure_table(table, ("Sıra", "Kitap No", "Kitap Adı", "Yazar", "Okunma"))
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        rows = self.service.most_read_books()
        table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            values = (
                index + 1, row["book_number"], row["title"],
                row["author"], row["loan_count"],
            )
            for column, value in enumerate(values):
                table.setItem(index, column, QTableWidgetItem(str(value)))
        layout.addWidget(table)
        return widget

    def _top_students_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        table = QTableWidget()
        configure_table(
            table,
            ("Sıra", "Öğrenci No", "Adı Soyadı", "Sınıf", "Şube", "Kitap Sayısı"),
        )
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        rows = self.service.top_students()
        table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            values = (
                index + 1,
                row["student_number"],
                f"{row['first_name']} {row['last_name']}",
                row["class_level"], row["branch"], row["loan_count"],
            )
            for column, value in enumerate(values):
                table.setItem(index, column, QTableWidgetItem(str(value)))
        layout.addWidget(table)
        return widget
