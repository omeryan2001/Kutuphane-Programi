"""Excel ice/disa aktarma ve SQLite yedekleme servisi."""

import sqlite3
from datetime import date, datetime
from pathlib import Path

from kutuphane.config import VERITABANI_YOLU, YEDEK_KLASORU
from kutuphane.services.catalog_service import CatalogError, CatalogService
from kutuphane.services.loan_service import LoanService


class DataTransferError(Exception):
    """Aktarim veya yedekleme sirasinda kullaniciya gosterilecek hata."""


class DataTransferService:
    BOOK_HEADERS = (
        "Kitap Numarasi", "Kitap Adi", "Yazar", "Yayinevi", "ISBN",
        "Kitap Turu", "Basim Yili", "Raf Numarasi", "Toplam Adet",
        "Mevcut Adet", "Aciklama",
    )
    STUDENT_HEADERS = (
        "Ogrenci Numarasi", "Adi", "Soyadi", "Sinifi", "Subesi",
        "Telefon", "E-posta", "Kayit Tarihi",
    )

    def __init__(self, database_path=VERITABANI_YOLU) -> None:
        self.database_path = Path(database_path)
        self.catalog = CatalogService(database_path)
        self.loans = LoanService(database_path)

    @staticmethod
    def _excel_modules():
        try:
            from openpyxl import Workbook, load_workbook
            from openpyxl.styles import Alignment, Font, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError as error:
            raise DataTransferError(
                "Excel paketi kurulu degil. Terminalde 'pip install openpyxl' calistirin."
            ) from error
        return Workbook, load_workbook, Alignment, Font, PatternFill, get_column_letter

    def export_books(self, output_path: str | Path) -> Path:
        rows = self.catalog.list_books()
        values = [
            (
                row["book_number"], row["title"], row["author"],
                row["publisher"], row["isbn"], row["category"],
                row["publication_year"], row["shelf_number"],
                row["total_quantity"], row["available_quantity"],
                row["description"],
            )
            for row in rows
        ]
        return self._export(output_path, "Kitaplar", self.BOOK_HEADERS, values)

    def export_students(self, output_path: str | Path) -> Path:
        rows = self.catalog.list_students()
        values = [
            (
                row["student_number"], row["first_name"], row["last_name"],
                row["class_level"], row["branch"], row["phone"], row["email"],
                self._excel_date(row["registration_date"]),
            )
            for row in rows
        ]
        return self._export(output_path, "Ogrenciler", self.STUDENT_HEADERS, values)

    def export_active_loans(self, output_path: str | Path) -> Path:
        headers = (
            "Ogrenci Numarasi", "Ogrenci", "Sinif/Sube", "Kitap Numarasi",
            "Kitap Adi", "Raf Numarasi", "Verilis Tarihi", "Son Teslim Tarihi",
        )
        rows = self.loans.list_active_loans()
        values = [
            (
                row["student_number"], f"{row['first_name']} {row['last_name']}",
                f"{row['class_level']}/{row['branch']}", row["book_number"],
                row["book_title"], row["shelf_number"] or "", self._excel_date(row["loan_date"]),
                self._excel_date(row["due_date"]),
            )
            for row in rows
        ]
        return self._export(output_path, "Odunc Verilenler", headers, values)

    def export_overdue_loans(self, output_path: str | Path) -> Path:
        headers = (
            "Ogrenci Numarasi", "Ogrenci", "Sinif/Sube", "Kitap Numarasi",
            "Kitap Adi", "Raf Numarasi", "Verilis Tarihi", "Son Teslim Tarihi", "Gecikme Gunu",
        )
        rows = self.loans.list_overdue_loans()
        values = [
            (
                row["student_number"], f"{row['first_name']} {row['last_name']}",
                f"{row['class_level']}/{row['branch']}", row["book_number"],
                row["book_title"], row["shelf_number"] or "", self._excel_date(row["loan_date"]),
                self._excel_date(row["due_date"]), row["overdue_days"],
            )
            for row in rows
        ]
        return self._export(output_path, "Geciken Kitaplar", headers, values)

    def import_books(self, input_path: str | Path, confirm_restore=None, *, review=None) -> dict:
        import re
        import unicodedata
        from contextlib import closing

        def norm(value):
            text = unicodedata.normalize("NFKD", str(value or "").lower().replace("ı", "i"))
            return re.sub("[^a-z0-9]", "", text)

        fields = {
            "book_number": "Kitap Numarası|Kitap No|Kitap Kodu|Demirbaş No|Demirbaş Numarası|Envanter No|Barkod|Barkod No|Kayıt No",
            "title": "Kitap Adı|Kitabın Adı|Eser Adı|Eserin Adı|Başlık|Kitap",
            "author": "Yazar|Yazarı|Yazar Adı|Yazar Adı Soyadı|Yazar Ad Soyad|Yazarın Adı Soyadı|Yazarlar",
            "publisher": "Yayınevi|Yayıncı",
            "isbn": "ISBN|ISBN No|ISBN13",
            "category": "Kitap Türü|Tür|Türü|Kategori|Konu",
            "publication_year": "Basım Yılı|Baskı Yılı|Yayın Yılı",
            "shelf_number": "Raf Numarası|Raf No|Raf|Raf Kodu",
            "total_quantity": "Toplam Adet|Adet|Kitap Adedi|Kopya Sayısı",
            "description": "Açıklama|Notlar",
        }
        aliases = {norm(v): key for key, values in fields.items() for v in values.split("|")}
        required = ("book_number", "title", "author")
        _, load_workbook, *_ = self._excel_modules()
        try:
            with closing(load_workbook(input_path, read_only=True, data_only=True)) as wb:
                candidates = []
                best = {}
                for sheet in wb.worksheets:
                    if sheet.sheet_state != "visible":
                        continue
                    sheet.reset_dimensions()
                    for number, row in enumerate(sheet.iter_rows(max_row=50, values_only=True), 1):
                        idx = {}
                        repeated = set()
                        for col, value in enumerate(row):
                            key = aliases.get(norm(value))
                            if key:
                                if key in idx:
                                    repeated.add(key)
                                idx[key] = col
                        score = sum(k in idx for k in required)
                        if score > sum(k in best for k in required):
                            best = idx
                        if score == 3:
                            candidates.append((sheet, number, idx, repeated))
                            break
                if not candidates:
                    missing = [fields[k].split("|")[0] for k in required if k not in best]
                    raise DataTransferError("İlk 50 satırda tanınmayan veya eksik başlıklar: " +
                        ", ".join(missing) + ". Üç başlık aynı satırda olmalı.")
                if len(candidates) > 1:
                    raise DataTransferError("Birden fazla kitap listesi bulundu: " +
                        ", ".join(s.title for s, *_ in candidates) +
                        ". İstediğiniz sayfayı ayrı bir .xlsx dosyasına kaydedin.")
                sheet, number, idx, repeated = candidates[0]
                if repeated:
                    raise DataTransferError("Aynı alan için birden fazla sütun bulundu: " +
                        ", ".join(fields[k].split("|")[0] for k in sorted(repeated)) +
                        ". Aktarım kopyasında her alan için tek sütun bırakın.")
                from kutuphane.database import database_connection
                lower_ascii=str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz")
                with database_connection(self.database_path) as conn:
                    inactive = {r["book_number"].translate(lower_ascii):r
                                for r in conn.execute("SELECT id,book_number,title,author,isbn FROM books WHERE is_active=0")}
                pending, errors, seen = [], [], set()
                imported = restored = 0
                for n, row in enumerate(sheet.iter_rows(min_row=number+1), number+1):
                    data = {}
                    for k, col in idx.items():
                        if col >= len(row) or row[col].value is None:
                            continue
                        cell = row[col]
                        v = cell.value
                        if isinstance(v, float) and v.is_integer():
                            v = int(v)
                        if k in ("book_number", "isbn") and isinstance(v, int) and re.fullmatch("0+", cell.number_format or ""):
                            v = str(v).zfill(len(cell.number_format))
                        if str(v).strip():
                            data[k] = str(v).strip()
                    if not data:
                        continue
                    try:
                        missing = [fields[k].split("|")[0] for k in required if not data.get(k)]
                        if missing:
                            raise CatalogError("Boş alan: " + ", ".join(missing))
                        for k in ("total_quantity", "publication_year"):
                            if k in data and not re.fullmatch(r"[0-9]{1,10}", data[k]):
                                raise CatalogError(fields[k].split("|")[0] + " tam sayı olmalı.")
                        code = data["book_number"].translate(lower_ascii)
                        if code in seen:
                            raise CatalogError("Aynı numara Excel dosyasında birden fazla kez geçiyor.")
                        old = inactive.get(code)
                        if old:
                            self.catalog.check_reimport(old, data)
                        self.catalog._validate_book(data)
                        seen.add(code)
                        pending.append((n,data,old["id"] if old else None))
                    except (CatalogError, TypeError, ValueError) as error:
                        errors.append(f"Satır {n}: {error}")
                if review is not None:
                    from .excel_update import apply_list
                    return apply_list(self, pending, errors, review)
                count=sum(old_id is not None for _,_,old_id in pending)
                if count and confirm_restore is not None and not confirm_restore(count):
                    raise DataTransferError("Aktarım iptal edildi. Hiçbir kitap değiştirilmedi.")
                for n,data,old_id in pending:
                    try:
                        self.catalog.create_book(data, reactivate=old_id is not None, restore_id=old_id)
                        imported += 1
                        restored += int(old_id is not None)
                    except (CatalogError, TypeError, ValueError) as error:
                        errors.append(f"Satır {n}: {error}")
                if not imported and not errors:
                    raise DataTransferError(f"{sheet.title} sayfasında {number}. satırdaki başlıkların altında kayıt bulunamadı. Formülleri değer olarak kaydetmeyi deneyin.")
                return dict(imported=imported, restored=restored, errors=errors, sheet=sheet.title)
        except DataTransferError:
            raise
        except Exception as error:
            raise DataTransferError("Aktarım durdu. Yeniden denemeden önce kitap listesini ve dosya biçimini kontrol edin.") from error

    def import_students(self, input_path: str | Path, progress=None) -> dict:
        from contextlib import closing
        from kutuphane.database import transaction
        _, load_workbook, *_ = self._excel_modules()
        pending, errors = [], []
        imported = duplicates = 0
        with closing(load_workbook(input_path, read_only=True, data_only=True)) as workbook:
            sheet = workbook.active
            if not sheet or not hasattr(sheet, "iter_rows"):
                raise DataTransferError("Öğrenci sayfası bulunamadı.")
            sheet.reset_dimensions()
            rows = sheet.iter_rows(values_only=True)
            headers = [str(v or "").strip() for v in next(rows, ())]
            self._require_headers(headers, self.STUDENT_HEADERS[:5])
            index = {header: position for position, header in enumerate(headers)}
            if any(headers.count(k)>1 for k in self.STUDENT_HEADERS):
                raise DataTransferError("Yinelenen öğrenci sütun başlığı var.")
            keys = ("student_number","first_name","last_name","class_level","branch","phone","email","registration_date")
            for n, row in enumerate(rows, 2):
                data = {k:self._value(row,index,h) for k,h in zip(keys,self.STUDENT_HEADERS)}
                if not any(v is not None and str(v).strip() for v in data.values()):
                    continue
                for k in keys:
                    if data[k] is None:
                        data[k] = ""
                reg = data["registration_date"]
                if isinstance(reg,datetime):
                    reg = reg.date()
                data["registration_date"] = str(reg or date.today())
                try:
                    pending.append(self.catalog._validate_student(data))
                except (CatalogError,TypeError,ValueError) as exc:
                    errors.append(f"Satır {n}: {exc}")
                if progress and n%50==0:
                    progress(f"Excel okunuyor • {n-1} satır incelendi",0,0)
        if not pending and not errors:
            raise DataTransferError("Dosyada öğrenci kaydı bulunamadı.")
        if pending:
            total=len(pending)
            if progress:
                progress("Öğrenciler kaydediliyor…",0,total)
            with transaction(self.database_path) as connection:
                connection.execute("BEGIN IMMEDIATE")
                for i, record in enumerate(pending,1):
                    cursor=connection.execute("""
                        INSERT INTO students (student_number, first_name, last_name,
                            class_level, branch, phone, email, registration_date)
                        VALUES (:student_number,:first_name,:last_name,:class_level,
                            :branch,:phone,:email,:registration_date)
                        ON CONFLICT(student_number) DO NOTHING
                    """,record)
                    imported += cursor.rowcount
                    duplicates += 1-cursor.rowcount
                    if progress and (i%20==0 or i==total):
                        progress("Öğrenciler kaydediliyor…",i,total)
        return dict(imported=imported,duplicates=duplicates,errors=errors)

    def backup_database(self, output_path: str | Path | None = None) -> Path:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        destination = Path(output_path) if output_path else (
            YEDEK_KLASORU / f"kutuphane_yedek_{timestamp}.db"
        )
        destination.parent.mkdir(parents=True, exist_ok=True)

        try:
            source = sqlite3.connect(self.database_path)
            target = sqlite3.connect(destination)
            with target:
                source.backup(target)
        except sqlite3.Error as error:
            raise DataTransferError("Veritabanı yedeği oluşturulamadı.") from error
        finally:
            if "source" in locals():
                source.close()
            if "target" in locals():
                target.close()
        return destination

    def restore_database(self, backup_path: str | Path) -> Path:
        """Gecerli bir yedegi yukler ve once mevcut veritabanini korur.

        Donus degeri, geri yukleme oncesinde otomatik olusturulan guvenlik
        yedeginin yoludur.
        """
        selected = Path(backup_path)
        if not selected.is_file():
            raise DataTransferError("Seçilen yedek dosyası bulunamadı.")
        try:
            if selected.resolve() == self.database_path.resolve():
                raise DataTransferError("Çalışan veritabanı yedek olarak seçilemez.")
        except OSError as error:
            raise DataTransferError("Yedek dosyası yolu okunamadı.") from error

        self._validate_database(selected)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
        safety_path = (
            self.database_path.parent
            / "yedekler"
            / f"geri_yukleme_oncesi_{timestamp}.db"
        )
        self.backup_database(safety_path)

        source = None
        target = None
        try:
            source = sqlite3.connect(selected.resolve().as_uri()+"?mode=ro", uri=True)
            target = sqlite3.connect(self.database_path)
            source.backup(target)
            target.commit()
        except sqlite3.Error as error:
            self._close_connections(source, target)
            source = target = None
            self._restore_safety_copy(safety_path)
            raise DataTransferError(
                "Yedek yuklenemedi. Mevcut veritabani korunarak geri alindi."
            ) from error
        finally:
            self._close_connections(source, target)

        try:
            self._validate_database(self.database_path)
        except DataTransferError:
            self._restore_safety_copy(safety_path)
            raise DataTransferError(
                "Yuklenen veritabani dogrulanamadi. Onceki veriler geri alindi."
            )
        return safety_path

    @staticmethod
    def _close_connections(*connections) -> None:
        for connection in connections:
            if connection is not None:
                connection.close()

    @staticmethod
    def _validate_database(path: Path) -> None:
        required = {"users", "books", "students", "loans", "settings"}
        connection = None
        try:
            connection = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise DataTransferError("Yedek dosyasının SQLite bütünlüğü bozuk.")
            rows = connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
            missing = required - {row[0] for row in rows}
            if missing:
                raise DataTransferError(
                    "Bu dosya gecerli bir kutuphane yedegi degil."
                )
        except sqlite3.Error as error:
            raise DataTransferError("Yedek SQLite dosyası olarak açılamadı.") from error
        finally:
            if connection is not None:
                connection.close()

    def _restore_safety_copy(self, safety_path: Path) -> None:
        source = target = None
        try:
            source = sqlite3.connect(f"file:{safety_path.resolve()}?mode=ro", uri=True)
            target = sqlite3.connect(self.database_path)
            source.backup(target)
            target.commit()
        except sqlite3.Error as error:
            raise DataTransferError(
                "Otomatik geri alma basarisiz. Guvenlik yedegi: " + str(safety_path)
            ) from error
        finally:
            self._close_connections(source, target)

    def _export(self, output_path, sheet_name, headers, rows) -> Path:
        Workbook, _, Alignment, Font, PatternFill, get_column_letter = self._excel_modules()
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = sheet_name
        sheet.append(headers)
        for row_number, row in enumerate(rows, 2):
            sheet.append(row)
            for column, value in enumerate(row, 1):
                if isinstance(value, str):
                    sheet.cell(row_number, column).data_type = "s"

        header_fill = PatternFill("solid", fgColor="173B67")
        for cell in sheet[1]:
            cell.fill = header_fill
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center")

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column_index, header in enumerate(headers, 1):
            maximum = len(str(header))
            for cell in sheet.iter_cols(
                min_col=column_index, max_col=column_index, min_row=2
            ):
                for item in cell:
                    maximum = max(maximum, len(str(item.value or "")))
                    if isinstance(item.value, (date, datetime)):
                        item.number_format = "yyyy-mm-dd"
            sheet.column_dimensions[get_column_letter(column_index)].width = min(
                max(maximum + 2, 12), 40
            )

        path = Path(output_path)
        if path.suffix.lower() != ".xlsx":
            path = path.with_suffix(".xlsx")
        path.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(path)
        return path

    @staticmethod
    def _require_headers(actual: list[str], required: tuple[str, ...]) -> None:
        missing = [header for header in required if header not in actual]
        if missing:
            raise DataTransferError(
                "Excel sutunlari eksik: " + ", ".join(missing)
            )

    @staticmethod
    def _value(row, index, header):
        position = index.get(header)
        return row[position] if position is not None and position < len(row) else None

    @staticmethod
    def _excel_date(value):
        return date.fromisoformat(value) if value else None
