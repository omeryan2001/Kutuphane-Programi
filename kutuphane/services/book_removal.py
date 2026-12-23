"""Yalnızca önizlemede onaylanan aktif kayıtları pasifleştirir."""
from kutuphane.database import transaction, database_connection
from kutuphane.services.backups import Backups
from kutuphane.services.catalog_service import CatalogError


def preview(connection, books):
    eligible, protected = [], []
    for book in books:
        row = connection.execute("""
            SELECT id, book_number, title, author, publisher, isbn, category,
                   publication_year, shelf_number, total_quantity, available_quantity,
                   description, updated_at,
                   EXISTS(SELECT 1 FROM loans WHERE book_id=books.id
                          AND status='borrowed') AS borrowed
            FROM books WHERE id=? AND is_active=1""", (book["id"],)).fetchone()
        if row is None or any(row[k]!=v for k,v in book.items()):
            raise CatalogError("Liste değişti. Kitapları yenileyip yeniden seçin.")
        if row["borrowed"] or row["available_quantity"] < row["total_quantity"]:
            protected.append(dict(row))
        else:
            eligible.append(dict(row))
    return eligible, protected


def plan(database, user, books):
    if not user.has_permission("*"):
        raise CatalogError("Bu işlem için yönetici yetkisi gerekiyor.")
    with database_connection(database) as conn:
        return preview(conn, books)


def apply_removal(database, user, books, approved):
    if not user.has_permission("*"):
        raise CatalogError("Bu işlem için yönetici yetkisi gerekiyor.")
    with transaction(database) as conn:
        conn.execute("BEGIN IMMEDIATE")
        eligible, protected = preview(conn, books)
        if not eligible or (eligible, protected) != approved:
            raise CatalogError("Kayıtlar değişti. Listeyi kontrol edip yeniden deneyin.")
        backup = Backups(database).save("silme")
        result=conn.executemany("""
            UPDATE books SET is_active=0, updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND is_active=1 AND available_quantity=total_quantity
              AND NOT EXISTS(SELECT 1 FROM loans WHERE book_id=books.id AND status='borrowed')
            """, [(b["id"],) for b in eligible])
        if result.rowcount != len(eligible):
            raise CatalogError("Kayıtlar değişti. İşlem geri alındı.")
    return backup
