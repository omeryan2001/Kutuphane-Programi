import tempfile
import unittest
from pathlib import Path

from kutuphane.database import database_connection, initialize_database
from kutuphane.services import CatalogError, CatalogService, ReportService


def student_data(number="1001"):
    return {
        "student_number": number,
        "first_name": "Ayse",
        "last_name": "Yilmaz",
        "class_level": "10",
        "branch": "A",
        "phone": "05551234567",
        "email": "ayse@example.com",
        "registration_date": "2026-08-20",
    }


def book_data():
    return {
        "book_number": "B-1",
        "title": "Deneme Kitabi",
        "author": "Deneme Yazari",
        "publisher": "Yayinevi",
        "isbn": "9780000000001",
        "category": "Roman",
        "publication_year": 2025,
        "shelf_number": "A-1",
        "total_quantity": 1,
        "description": "Test",
    }


class StudentDeletionPrivacyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "privacy.db"
        initialize_database(self.database)
        self.catalog = CatalogService(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def _add_returned_history(self, student_id: int) -> None:
        book_id = self.catalog.create_book(book_data())
        with database_connection(self.database) as connection:
            connection.execute(
                """
                INSERT INTO loans (
                    student_id, book_id, loan_date, due_date, return_date,
                    status, overdue_days
                ) VALUES (?, ?, '2026-01-01', '2026-01-15', '2026-01-10',
                          'returned', 0)
                """,
                (student_id, book_id),
            )
            connection.commit()

    def test_deletion_anonymizes_personal_information(self):
        student_id = self.catalog.create_student(student_data())
        self.catalog.deactivate_student(student_id)
        with database_connection(self.database) as connection:
            row = connection.execute(
                "SELECT * FROM students WHERE id = ?", (student_id,)
            ).fetchone()
        self.assertEqual(row["is_active"], 0)
        self.assertEqual(row["first_name"], "Silinmis")
        self.assertEqual(row["last_name"], "Ogrenci")
        self.assertNotEqual(row["student_number"], "1001")
        self.assertIsNone(row["phone"])
        self.assertIsNone(row["email"])

    def test_deleted_student_disappears_from_lists_search_and_ranking(self):
        student_id = self.catalog.create_student(student_data())
        self._add_returned_history(student_id)
        self.catalog.deactivate_student(student_id)
        self.assertEqual(self.catalog.list_students(""), [])
        reports = ReportService(self.database)
        self.assertEqual(reports.global_search("Ayse")["students"], [])
        self.assertEqual(reports.top_students(), [])
        self.assertEqual(sum(x["loan_count"] for x in reports.monthly_loan_counts()), 1)

    def test_student_number_can_be_reused_after_anonymization(self):
        old_id = self.catalog.create_student(student_data("1001"))
        self.catalog.deactivate_student(old_id)
        new_id = self.catalog.create_student(student_data("1001"))
        self.assertNotEqual(new_id, old_id)
        self.assertEqual(self.catalog.get_student(new_id)["student_number"], "1001")

    def test_student_with_active_loan_cannot_be_deleted(self):
        student_id = self.catalog.create_student(student_data())
        book_id = self.catalog.create_book(book_data())
        with database_connection(self.database) as connection:
            connection.execute(
                """
                INSERT INTO loans (student_id, book_id, loan_date, due_date, status)
                VALUES (?, ?, '2026-08-01', '2026-08-15', 'borrowed')
                """,
                (student_id, book_id),
            )
            connection.commit()
        with self.assertRaises(CatalogError):
            self.catalog.deactivate_student(student_id)
        self.assertEqual(self.catalog.get_student(student_id)["first_name"], "Ayse")

    def test_legacy_inactive_student_is_anonymized_on_startup(self):
        student_id = self.catalog.create_student(student_data())
        with database_connection(self.database) as connection:
            connection.execute(
                "UPDATE students SET is_active = 0 WHERE id = ?", (student_id,)
            )
            connection.commit()
        initialize_database(self.database)
        with database_connection(self.database) as connection:
            row = connection.execute(
                "SELECT * FROM students WHERE id = ?", (student_id,)
            ).fetchone()
        self.assertEqual(row["first_name"], "Silinmis")
        self.assertNotEqual(row["student_number"], "1001")
        self.assertIsNone(row["phone"])
        self.assertIsNone(row["email"])

    def test_bulk_deletion_anonymizes_multiple_students(self):
        first = self.catalog.create_student(student_data("2001"))
        second = self.catalog.create_student(student_data("2002"))
        result = self.catalog.bulk_deactivate_students([first, second])
        self.assertEqual(result["deleted"], 2)
        self.assertEqual(result["skipped_active_loans"], [])
        self.assertEqual(self.catalog.list_students(), [])
        with database_connection(self.database) as connection:
            rows = connection.execute(
                "SELECT * FROM students ORDER BY id"
            ).fetchall()
        self.assertTrue(all(row["is_active"] == 0 for row in rows))
        self.assertTrue(all(row["phone"] is None for row in rows))
        self.assertTrue(all(row["email"] is None for row in rows))

    def test_bulk_deletion_skips_student_with_active_loan(self):
        blocked = self.catalog.create_student(student_data("3001"))
        deletable = self.catalog.create_student(student_data("3002"))
        book_id = self.catalog.create_book(book_data())
        with database_connection(self.database) as connection:
            connection.execute(
                """
                INSERT INTO loans (student_id, book_id, loan_date, due_date, status)
                VALUES (?, ?, '2026-08-01', '2026-08-15', 'borrowed')
                """,
                (blocked, book_id),
            )
            connection.commit()
        result = self.catalog.bulk_deactivate_students([blocked, deletable])
        self.assertEqual(result["deleted"], 1)
        self.assertEqual(len(result["skipped_active_loans"]), 1)
        self.assertEqual(result["skipped_active_loans"][0]["id"], blocked)
        self.assertEqual(self.catalog.get_student(blocked)["student_number"], "3001")
        with self.assertRaises(CatalogError):
            self.catalog.get_student(deletable)

    def test_bulk_deletion_with_none_processes_all_active_students(self):
        self.catalog.create_student(student_data("4001"))
        self.catalog.create_student(student_data("4002"))
        result = self.catalog.bulk_deactivate_students(None)
        self.assertEqual(result["requested"], 2)
        self.assertEqual(result["deleted"], 2)
        self.assertEqual(self.catalog.list_students(), [])


if __name__ == "__main__":
    unittest.main()
