"""Kitap odunc verme, iade ve gecikme kurallari."""

import json
from datetime import date, timedelta

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection, transaction
from kutuphane.models import SessionUser


class LoanError(Exception):
    """Kullaniciya gosterilebilecek odunc islemi hatasi."""


class LoanService:
    def __init__(self, database_path=VERITABANI_YOLU) -> None:
        self.database_path = database_path

    def default_loan_days(self) -> int:
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT value FROM settings WHERE key = 'default_loan_days'"
            ).fetchone()
        return int(row["value"]) if row else 14

    def list_student_choices(self, query: str = "") -> list[dict]:
        pattern = f"%{query.strip()}%"
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT id, student_number, first_name, last_name,
                       class_level, branch
                FROM students
                WHERE is_active = 1
                  AND (
                      ? = '%%' OR student_number LIKE ? COLLATE NOCASE OR
                      first_name LIKE ? COLLATE NOCASE OR
                      last_name LIKE ? COLLATE NOCASE
                  )
                ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE
                """,
                (pattern, pattern, pattern, pattern),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_book_choices(self, query: str = "") -> list[dict]:
        pattern = f"%{query.strip()}%"
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT id, book_number, title, author, shelf_number, available_quantity
                FROM books
                WHERE is_active = 1 AND available_quantity > 0
                  AND (
                      ? = '%%' OR book_match(book_number, ?) OR
                      book_match(title, ?) OR
                      book_match(author, ?) OR
                      book_match(isbn, ?) OR shelf_key(shelf_number) = shelf_key(?)
                  )
                ORDER BY title COLLATE NOCASE
                """,
                (pattern, pattern, pattern, pattern, pattern, query.strip()),
            ).fetchall()
        return [dict(row) for row in rows]

    def create_loan(
        self,
        student_id: int,
        book_id: int,
        loan_date: date,
        due_date: date,
        user: SessionUser,
        notes: str = "",
    ) -> int:
        if not user.has_permission("loan_create"):
            raise LoanError("Odunc verme yetkiniz yok.")
        if due_date < loan_date:
            raise LoanError("Son teslim tarihi verilis tarihinden once olamaz.")

        with transaction(self.database_path) as connection:
            student = connection.execute(
                "SELECT id FROM students WHERE id = ? AND is_active = 1",
                (student_id,),
            ).fetchone()
            if student is None:
                raise LoanError("Aktif ogrenci kaydi bulunamadi.")

            setting = connection.execute(
                "SELECT value FROM settings WHERE key = 'max_active_loans'"
            ).fetchone()
            max_loans = int(setting["value"]) if setting else 3
            active_count = connection.execute(
                """
                SELECT COUNT(*) AS count FROM loans
                WHERE student_id = ? AND status = 'borrowed'
                """,
                (student_id,),
            ).fetchone()["count"]
            if active_count >= max_loans:
                raise LoanError(
                    f"Ogrencinin en fazla {max_loans} aktif odunc kaydi olabilir."
                )

            duplicate = connection.execute(
                """
                SELECT 1 FROM loans
                WHERE student_id = ? AND book_id = ? AND status = 'borrowed'
                """,
                (student_id, book_id),
            ).fetchone()
            if duplicate:
                raise LoanError("Bu kitap ogrencide zaten odunc gorunuyor.")

            updated = connection.execute(
                """
                UPDATE books
                SET available_quantity = available_quantity - 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND is_active = 1 AND available_quantity > 0
                """,
                (book_id,),
            )
            if updated.rowcount == 0:
                raise LoanError("Kitap kutuphanede mevcut degil.")

            cursor = connection.execute(
                """
                INSERT INTO loans (
                    student_id, book_id, loaned_by_user_id,
                    loan_date, due_date, status, notes
                ) VALUES (?, ?, ?, ?, ?, 'borrowed', ?)
                """,
                (
                    student_id,
                    book_id,
                    user.id,
                    loan_date.isoformat(),
                    due_date.isoformat(),
                    notes.strip() or None,
                ),
            )
            loan_id = int(cursor.lastrowid)
            connection.execute(
                """
                INSERT INTO audit_logs (
                    user_id, action, entity_type, entity_id, details
                ) VALUES (?, 'loan', 'loan', ?, ?)
                """,
                (
                    user.id,
                    loan_id,
                    json.dumps(
                        {"student_id": student_id, "book_id": book_id},
                        ensure_ascii=False,
                    ),
                ),
            )
        return loan_id

    def list_active_loans(self, query: str = "") -> list[dict]:
        pattern = f"%{query.strip()}%"
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT
                    loans.id, students.student_number,
                    students.first_name, students.last_name,
                    students.class_level, students.branch,
                    books.book_number, books.title AS book_title, books.shelf_number,
                    loans.loan_date, loans.due_date
                FROM loans
                JOIN students ON students.id = loans.student_id
                JOIN books ON books.id = loans.book_id
                WHERE loans.status = 'borrowed'
                  AND (
                      ? = '%%' OR students.student_number LIKE ? COLLATE NOCASE OR
                      students.first_name LIKE ? COLLATE NOCASE OR
                      students.last_name LIKE ? COLLATE NOCASE OR
                      book_match(books.book_number, ?) OR
                      book_match(books.title, ?) OR shelf_key(books.shelf_number) = shelf_key(?)
                  )
                ORDER BY loans.due_date, students.last_name COLLATE NOCASE
                """,
                (pattern, pattern, pattern, pattern, pattern, pattern, query.strip()),
            ).fetchall()
        return [dict(row) for row in rows]

    def return_loan(
        self,
        loan_id: int,
        return_date: date,
        user: SessionUser,
    ) -> int:
        return self.return_with_location(loan_id, return_date, user)[0]

    def return_with_location(self, loan_id: int, return_date: date, user: SessionUser):
        if not user.has_permission("loan_return"):
            raise LoanError("Kitap iade yetkiniz yok.")

        with transaction(self.database_path) as connection:
            loan = connection.execute(
                """
                SELECT loans.id, book_id, loan_date, due_date, books.title, books.shelf_number
                FROM loans JOIN books ON books.id=loans.book_id
                WHERE loans.id = ? AND status = 'borrowed'
                """,
                (loan_id,),
            ).fetchone()
            if loan is None:
                raise LoanError("Aktif odunc kaydi bulunamadi.")

            loan_date_value = date.fromisoformat(loan["loan_date"])
            due_date_value = date.fromisoformat(loan["due_date"])
            if return_date < loan_date_value:
                raise LoanError("Iade tarihi verilis tarihinden once olamaz.")

            overdue_days = max((return_date - due_date_value).days, 0)
            connection.execute(
                """
                UPDATE loans SET
                    returned_by_user_id = ?, return_date = ?,
                    status = 'returned', overdue_days = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (user.id, return_date.isoformat(), overdue_days, loan_id),
            )
            connection.execute(
                """
                UPDATE books SET
                    available_quantity = available_quantity + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND available_quantity < total_quantity
                """,
                (loan["book_id"],),
            )
            connection.execute(
                """
                INSERT INTO audit_logs (
                    user_id, action, entity_type, entity_id, details
                ) VALUES (?, 'return', 'loan', ?, ?)
                """,
                (
                    user.id,
                    loan_id,
                    json.dumps({"overdue_days": overdue_days}),
                ),
            )
        return overdue_days, loan["title"], loan["shelf_number"]

    def list_overdue_loans(self) -> list[dict]:
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT o.*, b.shelf_number FROM overdue_loans o JOIN books b ON b.id=o.book_id
                ORDER BY overdue_days DESC, last_name COLLATE NOCASE
                """
            ).fetchall()
        return [dict(row) for row in rows]
