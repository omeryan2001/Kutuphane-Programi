import tempfile
import unittest
from pathlib import Path

from kutuphane.database import database_connection, initialize_database
from kutuphane.services import (
    CatalogError,
    CatalogService,
    InactiveBookNumberError,
)


def book_data(title="Eski Kitap", quantity=1):
    return {
        "book_number": "KITAP-42",
        "title": title,
        "author": "Ornek Yazar",
        "publisher": "Ornek Yayinevi",
        "isbn": "9780000000042",
        "category": "Roman",
        "publication_year": 2024,
        "shelf_number": "R-42",
        "total_quantity": quantity,
        "description": "Test kitabi",
    }


class BookReactivationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "reactivation.db"
        initialize_database(self.database)
        self.service = CatalogService(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def test_inactive_number_requires_explicit_confirmation(self):
        book_id = self.service.create_book(book_data())
        self.service.deactivate_book(book_id)
        with self.assertRaises(InactiveBookNumberError):
            self.service.create_book(book_data("Yeni Kitap"))

    def test_inactive_book_is_reactivated_with_same_id_and_new_data(self):
        book_id = self.service.create_book(book_data())
        self.service.deactivate_book(book_id)
        restored_id = self.service.create_book(
            book_data("Yeni Kitap", quantity=3), reactivate=True
        )
        self.assertEqual(restored_id, book_id)
        restored = self.service.get_book(book_id)
        self.assertEqual(restored["title"], "Yeni Kitap")
        self.assertEqual(restored["total_quantity"], 3)
        self.assertEqual(restored["available_quantity"], 3)
        with database_connection(self.database) as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM books WHERE book_number = 'KITAP-42'"
            ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_active_duplicate_number_is_still_rejected(self):
        self.service.create_book(book_data())
        with self.assertRaises(CatalogError):
            self.service.create_book(book_data("Baska Kitap"), reactivate=True)


if __name__ == "__main__":
    unittest.main()
