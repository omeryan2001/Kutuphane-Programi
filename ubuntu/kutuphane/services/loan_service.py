"""Kitap odunc verme, iade ve gecikme kurallari."""

import json
from datetime import date, timedelta

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection, transaction
from kutuphane.database.search import book_search_clause, student_search_clause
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
        cleaned = query.strip()
        clause, params = student_search_clause(cleaned) if cleaned else ("1", {})
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                f"""
                SELECT id, student_number, first_name, last_name, class_level, branch
                FROM students WHERE is_active = 1 AND {clause}
                ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE
                """, params,
            ).fetchall()
        return [dict(row) for row in rows]

    def list_book_choices(self, query: str = "") -> list[dict]:
        cleaned = query.strip()
        clause = book_search_clause() if cleaned else "1"
        params = {"query": cleaned, "pattern": f"%{cleaned}%"} if cleaned else {}
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                f"""
                SELECT id, book_number, title, author, shelf_number, available_quantity
                FROM books WHERE is_active = 1 AND available_quantity > 0 AND {clause}
                ORDER BY title COLLATE NOCASE
                """, params,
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
        hold_id: str | None = None,
    ) -> int:
        if not user.has_permission("loan_create"):
            raise LoanError("Ödünç verme yetkiniz yok.")
        if loan_date > date.today():
            raise LoanError("Ödünç verme tarihi bugünden ileri olamaz.")
        if due_date < loan_date:
            raise LoanError("Son teslim tarihi veriliş tarihinden önce olamaz.")

        from .local_transition import required
        if self.database_path==VERITABANI_YOLU and required():
            raise LoanError("Önce Yönetici → Ayarlar → Web bölümünde eski ödünçleri kontrol edin.")
        with transaction(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            from .desk import now,release
            held=connection.execute("SELECT * FROM desk_holds WHERE student=? AND book=? AND state='held'",(student_id,book_id)).fetchone()
            if hold_id and (not held or held['id']!=hold_id or held['until_at']<=now()):
                raise LoanError("Rezervasyon iptal edildi veya süresi doldu. Listeyi kontrol edin.")
            if held:
                if not hold_id:
                    raise LoanError("Bu öğrenciye ayrılmış kitap için Rezervasyonlar → Teslim et seçeneğini kullanın.")
                release(connection,held,'delivered',now())
            student = connection.execute(
                "SELECT id FROM students WHERE id = ? AND is_active = 1",
                (student_id,),
            ).fetchone()
            if student is None:
                raise LoanError("Aktif öğrenci kaydı bulunamadı.")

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
                    f"Öğrencinin en fazla {max_loans} aktif ödünç kaydı olabilir."
                )

            duplicate = connection.execute(
                """
                SELECT 1 FROM loans
                WHERE student_id = ? AND book_id = ? AND status = 'borrowed'
                """,
                (student_id, book_id),
            ).fetchone()
            if duplicate:
                raise LoanError("Bu kitap öğrencide zaten ödünç görünüyor.")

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
                raise LoanError("Kitap kütüphanede mevcut değil.")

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
        if self.database_path==VERITABANI_YOLU:
            from .cloud_catalog import changed
            changed()
        return loan_id

    def list_active_loans(self, query: str = "") -> list[dict]:
        cleaned = query.strip()
        student_clause, params = student_search_clause(cleaned, "students") if cleaned else ("1", {})
        if cleaned:
            clause = f"({student_clause} OR {book_search_clause('books')})"
            params.update({"query": cleaned, "pattern": f"%{cleaned}%"})
        else:
            clause = "1"
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                f"""
                SELECT
                    loans.id, students.student_number,
                    students.first_name, students.last_name,
                    students.class_level, students.branch,
                    books.book_number, books.title AS book_title, books.shelf_number,
                    loans.loan_date, loans.due_date
                FROM loans
                JOIN students ON students.id = loans.student_id
                JOIN books ON books.id = loans.book_id
                WHERE loans.status = 'borrowed' AND {clause}
                ORDER BY loans.due_date, students.last_name COLLATE NOCASE
                """, params,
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
                raise LoanError("Aktif ödünç kaydı bulunamadı.")

            loan_date_value = date.fromisoformat(loan["loan_date"])
            due_date_value = date.fromisoformat(loan["due_date"])
            if return_date < loan_date_value:
                raise LoanError("İade tarihi veriliş tarihinden önce olamaz.")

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
        if self.database_path==VERITABANI_YOLU:
            from .cloud_catalog import changed
            changed()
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
