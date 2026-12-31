"""Türkçe arama anahtarı. Veritabanındaki metin değişmez."""
import unicodedata
import re

def search_key(value):
    text = unicodedata.normalize("NFKD",str(value or "").casefold().replace("ı","i"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.translate(str.maketrans("’‘ʼ–—‑","'''---")).split())

def book_match(value, pattern):
    # Çağıran servisler sorgunun çevresine % ekliyor. Kullanıcı girdisi düz metindir.
    needle = search_key(pattern[1:-1])
    if not needle or not value:
        return False
    text = search_key(value)
    if needle in text:
        return True
    plain = needle.replace("'","").replace("-"," ").strip()
    return bool(plain) and plain in text.replace("'","").replace("-"," ")


def catalog_shelf_key(value):
    """Normalize common shelf-code formats without changing stored labels."""
    text = search_key(value)
    match = re.fullmatch(r"([a-z]+)[ -]*(\d+)", text)
    return f"{match[1]}-{match[2]}" if match else text


def catalog_isbn_key(value):
    return re.sub(r"[ -]", "", search_key(value))


def book_search_clause(alias=""):
    """Shared free-text book search; shelf codes remain exact."""
    col = lambda name: f"{alias}.{name}" if alias else name
    columns = ("book_number", "title", "author", "publisher", "category",
               "publication_year", "description", "isbn")
    parts = [f"book_match({col(name)}, :pattern)" for name in columns]
    parts += [f"book_match(dewey({col('category')}), :pattern)",
              f"(catalog_isbn_key(:query) <> '' AND "
              f"instr(catalog_isbn_key({col('isbn')}), catalog_isbn_key(:query)) > 0)",
              f"catalog_shelf_key({col('shelf_number')}) = catalog_shelf_key(:query)"]
    return "(" + " OR ".join(parts) + ")"


def student_search_clause(query, alias=""):
    """Full-name/Turkish matching; exact class and branch for e.g. 10-A."""
    col = lambda name: f"{alias}.{name}" if alias else name
    group = re.fullmatch(r"(\d{1,2})(?:\s*[-/]\s*|\s+)([^\W\d_])", query)
    if group:
        return (f"({col('class_level')}=:grade AND shelf_key({col('branch')})=shelf_key(:branch))",
                {"grade": group[1], "branch": group[2]})
    parts = [
        f"book_match({col('student_number')}, :pattern)",
        f"book_match({col('first_name')} || ' ' || {col('last_name')}, :pattern)",
        f"book_match({col('class_level')}, :pattern)",
        f"book_match({col('branch')}, :pattern)",
    ]
    return "(" + " OR ".join(parts) + ")", {"pattern": f"%{query}%"}
