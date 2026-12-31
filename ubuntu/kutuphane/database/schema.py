"""SQLite veritabani semasi ve ilk surum tablolari."""

SCHEMA_VERSION = 1


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_versions (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'librarian')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    last_login_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_number TEXT NOT NULL COLLATE NOCASE UNIQUE,
    title TEXT NOT NULL COLLATE NOCASE,
    author TEXT NOT NULL COLLATE NOCASE,
    publisher TEXT COLLATE NOCASE,
    isbn TEXT COLLATE NOCASE,
    category TEXT COLLATE NOCASE,
    publication_year INTEGER CHECK (
        publication_year IS NULL
        OR publication_year BETWEEN 1000 AND 9999
    ),
    shelf_number TEXT COLLATE NOCASE,
    total_quantity INTEGER NOT NULL DEFAULT 1 CHECK (total_quantity >= 0),
    available_quantity INTEGER NOT NULL DEFAULT 1 CHECK (
        available_quantity >= 0
        AND available_quantity <= total_quantity
    ),
    description TEXT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_number TEXT NOT NULL COLLATE NOCASE UNIQUE,
    first_name TEXT NOT NULL COLLATE NOCASE,
    last_name TEXT NOT NULL COLLATE NOCASE,
    class_level TEXT NOT NULL COLLATE NOCASE,
    branch TEXT NOT NULL COLLATE NOCASE,
    phone TEXT,
    email TEXT COLLATE NOCASE,
    registration_date TEXT NOT NULL DEFAULT CURRENT_DATE,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    book_id INTEGER NOT NULL,
    loaned_by_user_id INTEGER,
    returned_by_user_id INTEGER,
    loan_date TEXT NOT NULL DEFAULT CURRENT_DATE,
    due_date TEXT NOT NULL,
    return_date TEXT,
    status TEXT NOT NULL DEFAULT 'borrowed' CHECK (
        status IN ('borrowed', 'returned')
    ),
    overdue_days INTEGER NOT NULL DEFAULT 0 CHECK (overdue_days >= 0),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (due_date >= loan_date),
    CHECK (
        (status = 'borrowed' AND return_date IS NULL)
        OR
        (status = 'returned' AND return_date IS NOT NULL)
    ),
    FOREIGN KEY (student_id) REFERENCES students(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (book_id) REFERENCES books(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (loaned_by_user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    FOREIGN KEY (returned_by_user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    description TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_books_title ON books(title);
CREATE INDEX IF NOT EXISTS idx_books_author ON books(author);
CREATE INDEX IF NOT EXISTS idx_books_isbn ON books(isbn);
CREATE INDEX IF NOT EXISTS idx_books_category ON books(category);
CREATE INDEX IF NOT EXISTS idx_students_number ON students(student_number);
CREATE INDEX IF NOT EXISTS idx_students_name ON students(last_name, first_name);
CREATE INDEX IF NOT EXISTS idx_loans_student ON loans(student_id);
CREATE INDEX IF NOT EXISTS idx_loans_book ON loans(book_id);
CREATE INDEX IF NOT EXISTS idx_loans_status_due ON loans(status, due_date);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);

CREATE VIEW IF NOT EXISTS book_availability AS
SELECT
    id,
    book_number,
    title,
    author,
    total_quantity,
    available_quantity,
    CASE
        WHEN is_active = 0 THEN 'passive'
        WHEN available_quantity > 0 THEN 'available'
        ELSE 'borrowed'
    END AS availability_status
FROM books;

CREATE VIEW IF NOT EXISTS overdue_loans AS
SELECT
    loans.id AS loan_id,
    students.id AS student_id,
    students.student_number,
    students.first_name,
    students.last_name,
    students.class_level,
    students.branch,
    books.id AS book_id,
    books.book_number,
    books.title AS book_title,
    loans.loan_date,
    loans.due_date,
    CAST(julianday(date('now', 'localtime')) - julianday(loans.due_date) AS INTEGER)
        AS overdue_days
FROM loans
JOIN students ON students.id = loans.student_id
JOIN books ON books.id = loans.book_id
WHERE loans.status = 'borrowed'
  AND date(loans.due_date) < date('now', 'localtime');

INSERT OR IGNORE INTO settings (key, value, description)
VALUES
    ('school_name', '', 'Okul adi'),
    ('club_name', 'KÜTÜPHANE PROGRAMI', 'Program adı'),
    ('default_loan_days', '14', 'Varsayilan odunc suresi'),
    ('max_active_loans', '3', 'Bir ogrencinin alabilecegi en fazla kitap');
"""

SCHEMA_SQL += """
CREATE TABLE IF NOT EXISTS desk_holds(
 id TEXT PRIMARY KEY, student INTEGER, book INTEGER,
 state TEXT NOT NULL, until_at TEXT NOT NULL, updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS desk_status ON desk_holds(state,book);
CREATE TRIGGER IF NOT EXISTS desk_student_changed AFTER UPDATE OF is_active,student_number ON students
 WHEN NEW.is_active=0 OR NEW.student_number<>OLD.student_number
 BEGIN
 UPDATE books SET available_quantity=min(total_quantity,available_quantity+1)
 WHERE id IN (SELECT book FROM desk_holds WHERE student=NEW.id AND state='held');
 UPDATE desk_holds SET state='cancelled',updated=datetime('now','+3 hours') WHERE student=NEW.id AND state='held';
 END;
"""
