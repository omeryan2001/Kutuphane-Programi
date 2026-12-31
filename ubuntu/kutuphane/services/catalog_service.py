"""Kitap ve ogrenci kayitlari icin is kurallari."""

import sqlite3
from datetime import date

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection, transaction
from kutuphane.database.search import book_search_clause, student_search_clause


class CatalogError(Exception):
    """Kullaniciya gosterilebilecek katalog hatasi."""


class InactiveBookNumberError(CatalogError):
    """Kitap numarasinin silinmis/pasif bir kayitta kullanildigini bildirir."""

    def __init__(self, book_id: int) -> None:
        super().__init__(
            "Bu kitap numarasi daha once silinmis bir kayitta kullanilmis."
        )
        self.book_id = book_id


class CatalogService:
    def __init__(self, database_path=VERITABANI_YOLU) -> None:
        self.database_path = database_path

    def list_books(self, query: str = "", field: str = "all", *, exact=False) -> list[dict]:
        columns = {
            "all": None,
            "title": "title",
            "author": "author",
            "isbn": "isbn",
            "category": "dewey(category)",
            "shelf_number": "shelf_number",
        }
        if field not in columns:
            raise CatalogError("Geçersiz kitap arama alanı.")

        sql = """
            SELECT id, book_number, title, author, publisher, isbn,
                   category, publication_year, shelf_number,
                   total_quantity, available_quantity, description
            FROM books
            WHERE is_active = 1
        """
        parameters: list[str] = []
        cleaned = query.strip()

        if cleaned:
            pattern = f"%{cleaned}%"
            selected_column = columns[field]
            if field == "shelf_number":
                sql += " AND catalog_shelf_key(shelf_number) = catalog_shelf_key(?)"
                parameters.append(cleaned)
            elif field == "isbn":
                if exact:
                    sql += " AND catalog_isbn_key(isbn) = catalog_isbn_key(?)"
                else:
                    sql += " AND catalog_isbn_key(?) <> '' AND instr(catalog_isbn_key(isbn), catalog_isbn_key(?)) > 0"
                    parameters.append(cleaned)
                parameters.append(cleaned)
            elif selected_column and exact:
                sql += f" AND TRIM({selected_column}) = ?"
                parameters.append(cleaned)
            elif selected_column:
                sql += f" AND book_match({selected_column}, ?)"
                parameters.append(pattern)
            else:
                sql += " AND " + book_search_clause()
                parameters = {"query": cleaned, "pattern": pattern}

        sql += " ORDER BY title COLLATE NOCASE, author COLLATE NOCASE"
        with database_connection(self.database_path) as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [dict(row) for row in rows]

    def filter_values(self, field: str) -> list[str]:
        """Distinct values from active local records, not from the current result."""
        columns = {
            "title": "title", "author": "author", "isbn": "isbn",
            "category": "dewey(category)", "shelf_number": "shelf_number",
        }
        column = columns.get(field)
        if column is None:
            return []
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                f"SELECT DISTINCT {column} AS value FROM books WHERE is_active=1 "
                "ORDER BY value COLLATE NOCASE"
            ).fetchall()
        return sorted({str(r["value"]).strip() for r in rows if r["value"] and str(r["value"]).strip()},
                      key=lambda v: (v.casefold(), v))

    def get_book(self, book_id: int) -> dict:
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT * FROM books WHERE id = ? AND is_active = 1",
                (book_id,),
            ).fetchone()
        if row is None:
            raise CatalogError("Kitap kaydı bulunamadı.")
        return dict(row)

    @staticmethod
    def check_reimport(existing, data):
        import unicodedata
        def key(value):
            value=unicodedata.normalize("NFC", value).casefold().replace("’", "'")
            return " ".join(value.split())
        if any(key(existing[k]) != key(data[k]) for k in ("title", "author")):
            raise CatalogError("Numara farklı bir pasif esere ait. Kitap adını ve yazarı kontrol edin.")
        def isbn(value):
            return "".join(str(value or "").replace("-", "").upper().split())
        old, new = isbn(existing["isbn"]), isbn(data.get("isbn"))
        if old not in ("", "NONE") and new and old != new:
            raise CatalogError("Pasif kaydın ISBN bilgisi farklı. Baskıyı kontrol edin.")

    def create_book(self, data: dict, reactivate: bool = False, *, restore_id=None) -> int:
        clean = self._validate_book(data)
        try:
            with transaction(self.database_path) as connection:
                if restore_id is not None:
                    connection.execute("BEGIN IMMEDIATE")
                existing = connection.execute(
                    """
                    SELECT *
                    FROM books
                    WHERE book_number = ? COLLATE NOCASE
                    """,
                    (clean["book_number"],),
                ).fetchone()

                if restore_id is not None:
                    if not existing or existing["id"] != restore_id or existing["is_active"]:
                        raise CatalogError("Kayıt durumu değişti. Listeyi kontrol edin.")
                    self.check_reimport(existing, data)
                    for k in ("publisher","isbn","category","publication_year","shelf_number","total_quantity","description"):
                        if k not in data:
                            clean[k] = existing[k]
                if existing is not None:
                    if existing["is_active"]:
                        raise CatalogError(
                            "Bu kitap numarasi aktif bir kitapta kullaniliyor."
                        )
                    if not reactivate:
                        raise InactiveBookNumberError(int(existing["id"]))

                    active_loan = connection.execute(
                        """
                        SELECT 1 FROM loans
                        WHERE book_id = ? AND status = 'borrowed'
                        """,
                        (existing["id"],),
                    ).fetchone()
                    if active_loan:
                        raise CatalogError(
                            "Silinmis kitap kaydinda aktif odunc islemi bulunuyor; "
                            "kayit yeniden etkinlestirilemedi."
                        )

                    connection.execute(
                        """
                        UPDATE books SET
                            title = ?, author = ?, publisher = ?, isbn = ?,
                            category = ?, publication_year = ?, shelf_number = ?,
                            total_quantity = ?, available_quantity = ?,
                            description = ?, is_active = 1,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ? AND is_active = 0
                        """,
                        (
                            clean["title"], clean["author"], clean["publisher"],
                            clean["isbn"], clean["category"],
                            clean["publication_year"], clean["shelf_number"],
                            clean["total_quantity"], clean["total_quantity"],
                            clean["description"], existing["id"],
                        ),
                    )
                    return int(existing["id"])

                cursor = connection.execute(
                    """
                    INSERT INTO books (
                        book_number, title, author, publisher, isbn,
                        category, publication_year, shelf_number,
                        total_quantity, available_quantity, description
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean["book_number"], clean["title"], clean["author"],
                        clean["publisher"], clean["isbn"], clean["category"],
                        clean["publication_year"], clean["shelf_number"],
                        clean["total_quantity"], clean["total_quantity"],
                        clean["description"],
                    ),
                )
                return int(cursor.lastrowid)
        except sqlite3.IntegrityError as error:
            raise CatalogError("Bu kitap numarası daha önce kullanılmış.") from error

    def update_book(self, book_id: int, data: dict) -> None:
        clean = self._validate_book(data)
        try:
            with transaction(self.database_path) as connection:
                current = connection.execute(
                    """
                    SELECT total_quantity, available_quantity
                    FROM books WHERE id = ? AND is_active = 1
                    """,
                    (book_id,),
                ).fetchone()
                if current is None:
                    raise CatalogError("Kitap kaydı bulunamadı.")

                borrowed = current["total_quantity"] - current["available_quantity"]
                if clean["total_quantity"] < borrowed:
                    raise CatalogError(
                        f"Bu kitabin {borrowed} adedi oduncte. Toplam adet azaltılamaz."
                    )
                new_available = clean["total_quantity"] - borrowed

                connection.execute(
                    """
                    UPDATE books SET
                        book_number = ?, title = ?, author = ?, publisher = ?,
                        isbn = ?, category = ?, publication_year = ?,
                        shelf_number = ?, total_quantity = ?,
                        available_quantity = ?, description = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        clean["book_number"], clean["title"], clean["author"],
                        clean["publisher"], clean["isbn"], clean["category"],
                        clean["publication_year"], clean["shelf_number"],
                        clean["total_quantity"], new_available,
                        clean["description"], book_id,
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise CatalogError("Bu kitap numarası daha önce kullanılmış.") from error

    def deactivate_book(self, book_id: int) -> None:
        with transaction(self.database_path) as connection:
            if connection.execute("SELECT 1 FROM desk_holds WHERE book=? AND state='held'",(book_id,)).fetchone():
                raise CatalogError("Önce rezervasyonu iptal edin.")
            active_loan = connection.execute(
                "SELECT 1 FROM loans WHERE book_id = ? AND status = 'borrowed'",
                (book_id,),
            ).fetchone()
            if active_loan:
                raise CatalogError("Ödünçte olan kitap silinemez.")
            cursor = connection.execute(
                """
                UPDATE books SET is_active = 0, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND is_active = 1
                """,
                (book_id,),
            )
            if cursor.rowcount == 0:
                raise CatalogError("Kitap kaydı bulunamadı.")

    def list_students(self, query: str = "") -> list[dict]:
        sql = """
            SELECT id, student_number, first_name, last_name, class_level,
                   branch, phone, email, registration_date
            FROM students
            WHERE is_active = 1
        """
        parameters = {}
        cleaned = query.strip()
        if cleaned:
            clause, parameters = student_search_clause(cleaned)
            sql += " AND " + clause
        sql += " ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE"

        with database_connection(self.database_path) as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [dict(row) for row in rows]

    def get_student(self, student_id: int) -> dict:
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT * FROM students WHERE id = ? AND is_active = 1",
                (student_id,),
            ).fetchone()
        if row is None:
            raise CatalogError("Öğrenci kaydı bulunamadı.")
        return dict(row)

    def create_student(self, data: dict) -> int:
        clean = self._validate_student(data)
        try:
            with transaction(self.database_path) as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO students (
                        student_number, first_name, last_name, class_level,
                        branch, phone, email, registration_date
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    tuple(clean.values()),
                )
                return int(cursor.lastrowid)
        except sqlite3.IntegrityError as error:
            raise CatalogError("Bu öğrenci numarası daha önce kullanılmış.") from error

    def update_student(self, student_id: int, data: dict) -> None:
        clean = self._validate_student(data)
        try:
            with transaction(self.database_path) as connection:
                cursor = connection.execute(
                    """
                    UPDATE students SET
                        student_number = ?, first_name = ?, last_name = ?,
                        class_level = ?, branch = ?, phone = ?, email = ?,
                        registration_date = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND is_active = 1
                    """,
                    (*clean.values(), student_id),
                )
                if cursor.rowcount == 0:
                    raise CatalogError("Öğrenci kaydı bulunamadı.")
        except sqlite3.IntegrityError as error:
            raise CatalogError("Bu öğrenci numarası daha önce kullanılmış.") from error

    def deactivate_student(self, student_id: int) -> None:
        with transaction(self.database_path) as connection:
            active_loan = connection.execute(
                "SELECT 1 FROM loans WHERE student_id = ? AND status = 'borrowed'",
                (student_id,),
            ).fetchone()
            if active_loan:
                raise CatalogError("Üzerinde kitap bulunan öğrenci silinemez.")
            cursor = connection.execute(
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
                    is_active = 0,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND is_active = 1
                """,
                (student_id,),
            )
            if cursor.rowcount == 0:
                raise CatalogError("Öğrenci kaydı bulunamadı.")

    def bulk_deactivate_students(
        self, student_ids: list[int] | None = None
    ) -> dict:
        """Secilen veya tum uygun ogrencileri guvenle anonimlestirir.

        ``student_ids`` None ise tum aktif ogrenciler ele alinir. Aktif oduncu
        bulunan ogrenciler degistirilmeden atlanir ve sonuc listesinde bildirilir.
        """
        requested_ids = None
        if student_ids is not None:
            requested_ids = list(dict.fromkeys(int(value) for value in student_ids))
            if not requested_ids:
                return {
                    "requested": 0,
                    "deleted": 0,
                    "skipped_active_loans": [],
                    "not_found": 0,
                }

        with transaction(self.database_path) as connection:
            parameters: list[int] = []
            where = "students.is_active = 1"
            if requested_ids is not None:
                placeholders = ",".join("?" for _ in requested_ids)
                where += f" AND students.id IN ({placeholders})"
                parameters.extend(requested_ids)

            rows = connection.execute(
                f"""
                SELECT students.id, students.student_number,
                       students.first_name, students.last_name,
                       EXISTS(
                           SELECT 1 FROM loans
                           WHERE loans.student_id = students.id
                             AND loans.status = 'borrowed'
                       ) AS has_active_loan
                FROM students
                WHERE {where}
                ORDER BY students.last_name COLLATE NOCASE,
                         students.first_name COLLATE NOCASE
                """,
                parameters,
            ).fetchall()

            skipped = [
                {
                    "id": int(row["id"]),
                    "student_number": row["student_number"],
                    "name": f"{row['first_name']} {row['last_name']}",
                }
                for row in rows
                if row["has_active_loan"]
            ]
            deletable_ids = [int(row["id"]) for row in rows if not row["has_active_loan"]]

            if deletable_ids:
                placeholders = ",".join("?" for _ in deletable_ids)
                cursor = connection.execute(
                    f"""
                    UPDATE students SET
                        student_number = '__SILINMIS_' || id || '_' ||
                                         hex(randomblob(8)) || '__',
                        first_name = 'Silinmis',
                        last_name = 'Ogrenci',
                        class_level = '-',
                        branch = '-',
                        phone = NULL,
                        email = NULL,
                        is_active = 0,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE is_active = 1 AND id IN ({placeholders})
                    """,
                    deletable_ids,
                )
                deleted = cursor.rowcount
            else:
                deleted = 0

        found_count = len(rows)
        not_found = (
            max(0, len(requested_ids) - found_count)
            if requested_ids is not None
            else 0
        )
        return {
            "requested": len(requested_ids) if requested_ids is not None else found_count,
            "deleted": deleted,
            "skipped_active_loans": skipped,
            "not_found": not_found,
        }

    @staticmethod
    def _validate_book(data: dict) -> dict:
        clean = {
            "book_number": str(data.get("book_number", "")).strip(),
            "title": str(data.get("title", "")).strip(),
            "author": str(data.get("author", "")).strip(),
            "publisher": str(data.get("publisher", "")).strip() or None,
            "isbn": str(data.get("isbn", "")).strip() or None,
            "category": str(data.get("category", "")).strip() or None,
            "publication_year": data.get("publication_year") or None,
            "shelf_number": str(data.get("shelf_number", "")).strip() or None,
            "total_quantity": int(data.get("total_quantity", 1)),
            "description": str(data.get("description", "")).strip() or None,
        }
        if not clean["book_number"] or not clean["title"] or not clean["author"]:
            raise CatalogError("Kitap numarası, kitap adı ve yazar zorunludur.")
        if clean["total_quantity"] < 1:
            raise CatalogError("Kitap adedi en az 1 olmalıdır.")
        year = clean["publication_year"]
        if year is not None and not 1000 <= int(year) <= 9999:
            raise CatalogError("Basım yılı geçersiz.")
        return clean

    @staticmethod
    def _validate_student(data: dict) -> dict:
        clean = {
            "student_number": str(data.get("student_number", "")).strip(),
            "first_name": str(data.get("first_name", "")).strip(),
            "last_name": str(data.get("last_name", "")).strip(),
            "class_level": str(data.get("class_level", "")).strip(),
            "branch": str(data.get("branch", "")).strip(),
            "phone": str(data.get("phone", "")).strip() or None,
            "email": str(data.get("email", "")).strip() or None,
            "registration_date": str(
                data.get("registration_date") or date.today().isoformat()
            ),
        }
        required = ("student_number", "first_name", "last_name", "class_level", "branch")
        if any(not clean[key] for key in required):
            raise CatalogError("Numara, ad, soyad, sınıf ve şube zorunludur.")
        if clean["email"] and "@" not in clean["email"]:
            raise CatalogError("E-posta adresi geçersiz.")
        try:
            date.fromisoformat(clean["registration_date"])
        except ValueError as error:
            raise CatalogError("Kayıt tarihi geçersiz.") from error
        return clean
