"""Doğrudan kitap sorgularını yerel katalogdan yanıtlar."""
import re
from kutuphane.database.search import search_key
from kutuphane.services.catalog_service import CatalogService

def lookup(database, question):
    query = search_key(question).strip(' ?!.“”"')
    if not query:
        return None
    text = re.sub(r"^(?:kutuphanede|kutuphanemizde|katalogda|rafta|kitap ara|kitap adi)[: ]+", "", query)
    text = re.sub(r" (?:var ?mi|mevcut ?mu|nerede|hangi rafta|ariyorum|bulunuyor ?mu|kim yazdi|yazari kim)$","",text)
    text = re.sub(r" (?:isimli |adli |diye bir )?(?:kitabi|kitap|eseri|romani)$","",text)
    text = re.sub(r" (?:kutuphanede|kutuphanemizde|katalogda|rafta)$","",text).strip(' “”"')
    if len(text)<2 or text in {"kitap","kitaplar","bir","hangi","ne","kac","kac kitap","kac tane","toplam kac"}:
        return None
    catalog=CatalogService(database)
    rows=catalog.list_books(query,"title")
    if not rows and text!=query:
        rows=catalog.list_books(text,"title")
    if not rows:
        rows=[b for b in catalog.list_books(text) if any(text in search_key(b[k]) for k in ("book_number","isbn","author"))]
    if not rows:
        if text!=query and not re.search(r"\b(kac|hangi|ilgili|tavsiye|oner|odunc|geciken|hakkinda|konulu|ogrenci)\b",query):
            return "Bu ifadeyle eşleşen etkin bir kitap kaydı bulamadım. Başlığın bir bölümünü veya kitap numarasını deneyin."
        return None
    rows.sort(key=lambda b: search_key(b["title"]) not in (text,query))
    lines=[f"Katalogda {len(rows)} eşleşme bulundu."]
    for b in rows[:12]:
        stock=f"{b['available_quantity']} / {b['total_quantity']} mevcut" if b["available_quantity"] else "Şu an ödünçte"
        shelf="Raf "+b["shelf_number"] if b["shelf_number"] else "Raf belirtilmemiş"
        lines.append(f"• {b['title']} — {b['author']}\n  {b['book_number']} · {shelf} · {stock}")
    if len(rows)>12:
        lines.append("İlk 12 kayıt gösterildi. Başlığı biraz daha uzun yazabilirsiniz.")
    return "\n".join(lines)
