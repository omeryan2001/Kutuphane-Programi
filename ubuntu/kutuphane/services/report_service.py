"""Birlesik arama, istatistik ve raporlama sorgulari."""

from datetime import date

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection, dashboard_summary
from kutuphane.database.search import book_search_clause, student_search_clause


class ReportService:
    def __init__(self, database_path=VERITABANI_YOLU) -> None:
        self.database_path = database_path

    def global_search(self, query: str) -> dict[str, list[dict]]:
        cleaned = query.strip()
        if not cleaned:
            return {"books": [], "students": []}
        book_clause = book_search_clause()
        student_clause, student_params = student_search_clause(cleaned)
        with database_connection(self.database_path) as connection:
            books = connection.execute(
                f"""
                SELECT id, book_number, title, author, isbn, category,
                       shelf_number, total_quantity, available_quantity,
                       (SELECT count(*) FROM desk_holds WHERE book=books.id AND state='held') AS reserved,
                       (SELECT count(*) FROM loans WHERE book_id=books.id AND status='borrowed') AS borrowed
                FROM books
                WHERE is_active = 1 AND {book_clause}
                ORDER BY title COLLATE NOCASE, id
                """,
                {"pattern": f"%{cleaned}%", "query": cleaned},
            ).fetchall()
            students = connection.execute(
                f"""
                SELECT id, student_number, first_name, last_name,
                       class_level, branch, phone, email
                FROM students
                WHERE is_active = 1 AND {student_clause}
                ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE, id
                """,
                student_params,
            ).fetchall()

        return {
            "books": [dict(row) for row in books],
            "students": [dict(row) for row in students],
        }

    def summary(self) -> dict[str, int]:
        return dashboard_summary(self.database_path)

    def most_read_books(self, limit: int = 10) -> list[dict]:
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT books.book_number, books.title, books.author,
                       COUNT(loans.id) AS loan_count
                FROM books
                JOIN loans ON loans.book_id = books.id
                GROUP BY books.id
                ORDER BY loan_count DESC, books.title COLLATE NOCASE
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def top_students(self, limit: int = 10) -> list[dict]:
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT students.student_number, students.first_name,
                       students.last_name, students.class_level,
                       students.branch, COUNT(loans.id) AS loan_count
                FROM students
                JOIN loans ON loans.student_id = students.id
                WHERE students.is_active = 1
                GROUP BY students.id
                ORDER BY loan_count DESC, students.last_name COLLATE NOCASE
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def monthly_loan_counts(self, month_count: int = 12) -> list[dict]:
        months = self._last_months(month_count)
        first_month = months[0]

        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT substr(loan_date, 1, 7) AS month,
                       COUNT(*) AS loan_count
                FROM loans
                WHERE substr(loan_date, 1, 7) >= ?
                GROUP BY substr(loan_date, 1, 7)
                ORDER BY month
                """,
                (first_month,),
            ).fetchall()

        counts = {row["month"]: int(row["loan_count"]) for row in rows}
        return [
            {"month": month, "loan_count": counts.get(month, 0)}
            for month in months
        ]

    @staticmethod
    def _last_months(month_count: int) -> list[str]:
        today = date.today()
        absolute_month = today.year * 12 + today.month - 1
        result = []
        for offset in range(month_count - 1, -1, -1):
            value = absolute_month - offset
            year, zero_based_month = divmod(value, 12)
            result.append(f"{year:04d}-{zero_based_month + 1:02d}")
        return result
