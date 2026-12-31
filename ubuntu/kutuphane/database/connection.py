"""SQLite baglantisi ve transaction yardimcilari."""

import sqlite3
from kutuphane.dewey import main_class
from kutuphane.database.search import book_match, search_key, catalog_shelf_key, catalog_isbn_key
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from kutuphane.config import VERITABANI_YOLU


def create_connection(database_path: Path | str = VERITABANI_YOLU) -> sqlite3.Connection:
    """Foreign key destegi acik bir SQLite baglantisi olusturur."""
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        path,
        timeout=10,
        detect_types=sqlite3.PARSE_DECLTYPES
    )
    connection.create_function("book_match", 2, book_match, deterministic=True)
    connection.create_function("shelf_key", 1, search_key, deterministic=True)
    connection.create_function("catalog_shelf_key", 1, catalog_shelf_key, deterministic=True)
    connection.create_function("catalog_isbn_key", 1, catalog_isbn_key, deterministic=True)
    connection.create_function("dewey", 1, main_class, deterministic=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


@contextmanager
def database_connection(
    database_path: Path | str = VERITABANI_YOLU,
) -> Iterator[sqlite3.Connection]:
    """Baglantiyi islem sonunda otomatik kapatir."""
    connection = create_connection(database_path)
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def transaction(
    database_path: Path | str = VERITABANI_YOLU,
) -> Iterator[sqlite3.Connection]:
    """Basarida commit, hatada rollback yapan transaction acar."""
    connection = create_connection(database_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
