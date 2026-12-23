"""Türkçe arama anahtarı. Veritabanındaki metin değişmez."""
import unicodedata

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
