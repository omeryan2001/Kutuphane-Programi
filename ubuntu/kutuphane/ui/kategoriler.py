"""Kitap türü alanını kullanarak toplu düzenleme ve katalog çıktısı."""
from .journal import audit
from datetime import date
from html import escape
from itertools import groupby
from kutuphane.dewey import main_class, CLASSES, EMPTY
import sqlite3

from kutuphane.ui.turkce import hata
from PySide6.QtCore import Qt, QSaveFile, QIODevice, QTimer
from PySide6.QtGui import QPdfWriter, QPageSize, QTextDocument
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QMessageBox, QFileDialog)

from kutuphane.database.connection import database_connection, transaction
from kutuphane.database.search import search_key

DEFAULTS = CLASSES
FIELDS = ('book_number', 'title', 'author', 'shelf_number', 'category')
HEADERS = ('Kitap no', 'Kitap adı', 'Yazar', 'Raf', 'Kategori')


def catalog():
    with database_connection() as db:
        books = [dict(row) for row in db.execute("""
            SELECT id, book_number, title, author, shelf_number, category
            FROM books WHERE is_active=1""")]
    for book in books:
        book['raw_category'] = book['category']
        book['category'] = main_class(book['category'])
        book['key'] = search_key(book['category']) if book['category'] != EMPTY else ''
        book['query'] = search_key(' '.join(book[k] or '' for k in FIELDS))
    return sorted(books, key=lambda b: (not b['key'], b['key'], search_key(b['title'])))


def assign(books, name):
    with transaction() as db:
        for b in books:
            result = db.execute("""UPDATE books SET category=?, updated_at=CURRENT_TIMESTAMP
                WHERE id=? AND is_active=1 AND category COLLATE BINARY IS ?""",
                (name, b['id'], b.get('raw_category', b['category'])))
            if result.rowcount != 1:
                raise ValueError('Kitap listesi değişti. Listeyi yenileyip tekrar deneyin.')


def export_pdf(path, books):
    output = QSaveFile(path)
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    writer = QPdfWriter(output)
    writer.setResolution(96)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setTitle('Kütüphane • Kategori listesi')
    html = ['<h2 style="color:#154b62">Kütüphane Programı · Kitap listesi</h2>',
            f'{date.today():%d.%m.%Y} &nbsp; • &nbsp; {len(books)} kitap kaydı']
    for _, group in groupby(books, key=lambda b: b['key']):
        rows = list(group)
        label = escape((rows[0]['category'] or '').strip() or 'Kategorisiz')
        html.append(f'<p></p><table width="100%" cellspacing="0" cellpadding="5">'
                    f'<thead><tr bgcolor="#184860"><td colspan="4"><b style="color:white">'
                    f'{label} · {len(rows)} kayıt</b></td></tr><tr bgcolor="#d5e8ed">')
        for heading, width in zip(HEADERS, (16, 44, 27, 13)):
            html.append(f'<td width="{width}%"><b>{heading}</b></td>')
        html.append('</tr></thead>')
        for i, row in enumerate(rows):
            color = '#f0f5f7' if i % 2 else '#ffffff'
            html.append(f'<tr bgcolor="{color}">' + ''.join(
                '<td>'+escape(row[k] or '—')+'</td>' for k in FIELDS[:4])+'</tr>')
        html.append('</table>')
    doc = QTextDocument()
    doc.setDefaultStyleSheet('body {font-family: DejaVu Sans; font-size: 10pt;}')
    doc.setHtml('<body>'+''.join(html)+'</body>')
    doc.print_(writer)
    del writer
    if output.size() < 100 or not output.commit():
        raise OSError(output.errorString())


class Categories(QWidget):
    def __init__(self,user=None):
        super().__init__()
        self.user=user
        root = QVBoxLayout(self)
        root.addWidget(QLabel('Bir veya birden fazla kitap seçip Dewey ana sınıfını belirleyin.'))
        filters = QHBoxLayout()
        self.filter = QComboBox()
        self.search = QLineEdit()
        self.search.setPlaceholderText('Kitap adı, yazar, numara veya raf ara')
        refresh = QPushButton('Yenile')
        filters.addWidget(self.filter)
        filters.addWidget(self.search, 1)
        filters.addWidget(refresh)
        root.addLayout(filters)
        self.table = QTableWidget(0, len(FIELDS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(2, 155)
        self.table.setColumnWidth(3, 70)
        self.table.setColumnWidth(4, 260)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table)
        actions = QHBoxLayout()
        self.count = QLabel()
        select = QPushButton('Listedekileri seç')
        self.target = QComboBox()
        self.target.setPlaceholderText('Dewey sınıfı seçin')
        apply = QPushButton('Seçilenlere uygula')
        for widget in (self.count, select, self.target, apply):
            actions.addWidget(widget, int(widget is self.target))
        root.addLayout(actions)
        pdf = QPushButton('Filtrelenen listeyi PDF olarak kaydet')
        root.addWidget(pdf)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.render)
        self.search.textChanged.connect(lambda: self.timer.start(200))
        self.filter.currentIndexChanged.connect(self.render)
        select.clicked.connect(self.table.selectAll)
        refresh.clicked.connect(self.reload)
        apply.clicked.connect(self.save)
        pdf.clicked.connect(self.pdf)
        self.table.itemSelectionChanged.connect(self.counter)
        self.books = self.visible = []
        self.reload()

    def reload(self):
        try:
            self.books = catalog()
        except sqlite3.Error as e:
            QMessageBox.warning(self, 'Liste alınamadı', hata(e))
            return
        key = self.filter.currentData()
        names = {search_key(label):label for label in CLASSES}
        self.filter.blockSignals(True)
        self.filter.clear()
        self.filter.addItem('Tüm kategoriler', None)
        for k, label in names.items():
            self.filter.addItem(label, k)
        self.filter.addItem(EMPTY, '')
        self.filter.setCurrentIndex(max(0, self.filter.findData(key)))
        self.filter.blockSignals(False)
        self.target.clear()
        self.target.addItems(CLASSES)
        self.target.setCurrentIndex(-1)
        self.render()

    def counter(self):
        self.count.setText(f'{len(self.visible)} kayıt · {len(self.table.selectionModel().selectedRows())} seçili')

    def render(self):
        self.timer.stop()
        key = self.filter.currentData()
        query = search_key(self.search.text())
        self.visible = [b for b in self.books if (key is None or key == b['key']) and query in b['query']]
        self.table.setUpdatesEnabled(False)
        self.table.clearSelection()
        self.table.setRowCount(len(self.visible))
        for i, b in enumerate(self.visible):
            for j, k in enumerate(FIELDS):
                self.table.setItem(i, j, QTableWidgetItem(b[k] or '—'))
        self.table.setUpdatesEnabled(True)
        self.counter()

    def save(self):
        if self.timer.isActive():
            self.render()
        rows = [self.visible[idx.row()] for idx in self.table.selectionModel().selectedRows()]
        name = self.target.currentText().strip()
        if not rows or not name:
            QMessageBox.information(self, 'Kategori', 'Kitap ve kategori seçin.')
            return
        if QMessageBox.question(self, 'Kategori değişikliği',
                f'{len(rows)} kitabın mevcut türü “{name}” olarak değiştirilsin mi?') != QMessageBox.StandardButton.Yes:
            return
        try:
            assign(rows, name)
            audit(self.user,f"Kategori değiştirildi · {len(rows)} kitap")
        except (sqlite3.Error, ValueError) as e:
            QMessageBox.warning(self, 'Değişiklik kaydedilemedi', hata(e))
        self.reload()

    def pdf(self):
        if self.timer.isActive():
            self.render()
        if not self.visible:
            QMessageBox.information(self, 'PDF', 'Listede kitap yok.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Kitap listesi', 'Kitap_Kategorileri.pdf', 'PDF (*.pdf)')
        if path:
            try:
                export_pdf(path if path.lower().endswith('.pdf') else path+'.pdf', self.visible)
            except (OSError, RuntimeError) as e:
                QMessageBox.warning(self, 'PDF kaydedilemedi', hata(e))
            else:
                QMessageBox.information(self, 'PDF', f'{len(self.visible)} kayıt PDF olarak kaydedildi.')
