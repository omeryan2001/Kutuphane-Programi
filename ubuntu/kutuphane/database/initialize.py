"""Veritabaninin ilk kurulumunu ve temel denetimini yapar."""

from pathlib import Path

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database.connection import transaction
from kutuphane.database.schema import SCHEMA_SQL, SCHEMA_VERSION


def initialize_database(database_path: Path | str = VERITABANI_YOLU) -> Path:
    """Tablolari olusturur ve uygulanan sema surumunu kaydeder."""
    path = Path(database_path)

    with transaction(path) as connection:
        connection.executescript(SCHEMA_SQL)
        # Eski surumlerde yalnizca is_active=0 yapilan ogrencilerin kisisel
        # bilgilerini uygulama acilisinda geriye donuk olarak anonimlestirir.
        connection.execute(
            """
            UPDATE students SET
                student_number = '__SILINMIS_' || id || '_' ||
                                 hex(randomblob(8)) || '__',
                first_name = 'Silinmis',
                last_name = 'Ogrenci',
                class_level = '-',
                branch = '-',
                phone = NULL,
                email = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE is_active = 0
              AND (
                  first_name <> 'Silinmis' OR last_name <> 'Ogrenci' OR
                  phone IS NOT NULL OR email IS NOT NULL OR
                  student_number NOT GLOB '__SILINMIS_*'
              )
            """
        )
        connection.execute(
            "INSERT OR IGNORE INTO schema_versions (version) VALUES (?)",
            (SCHEMA_VERSION,)
        )

    return path


def database_summary(database_path: Path | str = VERITABANI_YOLU) -> dict[str, int]:
    """Ana tablolarin kayit sayilarini dondurur."""
    path = Path(database_path)
    table_names = ("users", "books", "students", "loans")
    summary: dict[str, int] = {}

    with transaction(path) as connection:
        for table_name in table_names:
            row = connection.execute(
                f"SELECT COUNT(*) AS count FROM {table_name}"
            ).fetchone()
            summary[table_name] = int(row["count"])

    return summary


def dashboard_summary(database_path: Path | str = VERITABANI_YOLU) -> dict[str, int]:
    """Ana panelde gösterilecek güncel sayaçları döndürür."""
    path = Path(database_path)

    with transaction(path) as connection:
        connection.execute("BEGIN")
        book_row = connection.execute(
            """
            SELECT
                COALESCE(SUM(total_quantity), 0) AS total_books,
                COALESCE(SUM(available_quantity), 0) AS available_books
            FROM books
            WHERE is_active = 1
            """
        ).fetchone()
        student_row = connection.execute(
            "SELECT COUNT(*) AS count FROM students WHERE is_active = 1"
        ).fetchone()
        loan_row = connection.execute(
            "SELECT COUNT(*) AS count FROM loans WHERE status = 'borrowed'"
        ).fetchone()
        overdue_row = connection.execute(
            "SELECT COUNT(*) AS count FROM overdue_loans"
        ).fetchone()

    return {
        "total_books": int(book_row["total_books"]),
        "available_books": int(book_row["available_books"]),
        "total_students": int(student_row["count"]),
        "active_loans": int(loan_row["count"]),
        "overdue_loans": int(overdue_row["count"]),
    }
