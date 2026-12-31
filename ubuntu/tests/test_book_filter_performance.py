"""Regression: switching fields must not stall the book register."""
import os
import tempfile
import unittest
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox
from kutuphane.database import initialize_database, transaction
from kutuphane.models import SessionUser
from kutuphane.services import CatalogService
from kutuphane.ui.kitaplar_penceresi import KitaplarPenceresi
from PySide6.QtCore import Qt

class BookFilterPerformance(unittest.TestCase):
    def test_large_catalog(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.db"
            initialize_database(path)
            with transaction(path) as db:
                db.executemany("""INSERT INTO books(book_number,title,author,isbn,
                    category,shelf_number,total_quantity,available_quantity)
                    VALUES(?,?,?,?,?,?,1,1)""",
                    [(f"KTP-{i:05d}",f"Eser {i:05d}", "Yazar",f"978{i:09d}",
                      "800" if i%2 else "900","A-1" if i%2 else "A-10")
                     for i in range(8000)])
            service = CatalogService(path)
            w = KitaplarPenceresi(SessionUser(1,"admin","Test","admin"),service)
            try:
                w.show()
                app.processEvents()
                self.assertEqual(w.table.rowCount(),8000)
                with patch.object(service,"list_books",wraps=service.list_books) as calls:
                    start = perf_counter()
                    for index in range(1,6):
                        w.search_field.setCurrentIndex(index)
                        app.processEvents()
                    self.assertLess(perf_counter()-start,5)
                    calls.assert_not_called()
                    w.search_text.setText("A-1")
                    self.assertEqual(w.table.rowCount(),4000)
                    self.assertEqual(w.table.item(0,7).text(),"A-1")
                    self.assertEqual(w.table.item(0,0).data(Qt.ItemDataRole.UserRole),w.books[0]["id"])
                    w.search_field.setCurrentIndex(1)
                    self.assertEqual(w.table.rowCount(),0)
                    w.search_field.setCurrentIndex(5)
                    self.assertEqual(w.table.rowCount(),4000)
                    start=perf_counter()
                    w.search_text.clear()
                    app.processEvents()
                    self.assertEqual(w.table.rowCount(),8000)
                    self.assertLess(perf_counter()-start,5)
                    self.assertEqual(len(service.list_books()),8000)
            finally:
                w.close()

    def test_failed_query_disables_stale_bulk_actions(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.db"
            initialize_database(path)
            service=CatalogService(path)
            service.create_book(dict(book_number="1",title="Eser",author="Yazar"))
            w=KitaplarPenceresi(SessionUser(1,"admin","Test","admin"),service)
            try:
                self.assertTrue(w.all_button.isEnabled())
                from sqlite3 import OperationalError
                with patch.object(service,"list_books",side_effect=OperationalError("database is locked")), patch.object(QMessageBox,"warning") as warning:
                    w.search_text.setText("Test")
                    warning.assert_called_once()
                    self.assertFalse(w.filtered_button.isEnabled())
                    self.assertFalse(w.all_button.isEnabled())
                    w.remove_scope("filtered")
                self.assertEqual(len(service.list_books()),1)
                w.search_text.clear()
                self.assertTrue(w.all_button.isEnabled())
            finally:
                w.close()
