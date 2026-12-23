"""Yerel Ollama modeliyle guvenli kutuphane asistani."""

import json
import re
import unicodedata
import urllib.error
import urllib.request

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection


class AIError(Exception):
    """Kullaniciya gosterilebilecek yapay zeka hatasi."""


class OllamaClient:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "gemma3:4b",
        timeout: int = 180,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "stream": False,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "options": {"temperature": 0.25},
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + "/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            if error.code == 404:
                raise AIError(
                    f"'{self.model}' modeli bulunamadi. Terminalde "
                    f"'ollama pull {self.model}' komutunu calistirin."
                ) from error
            raise AIError(f"Ollama hatasi ({error.code}): {detail[:250]}") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise AIError(
                "Ollama servisine ulasilamadi. Ollama uygulamasini acin ve "
                f"'{self.model}' modelinin kurulu oldugunu kontrol edin."
            ) from error
        except (json.JSONDecodeError, KeyError) as error:
            raise AIError("Ollama gecersiz bir yanit dondurdu.") from error

        content = result.get("message", {}).get("content", "").strip()
        if not content:
            raise AIError("Yapay zeka bos yanit dondurdu.")
        return content


class AIService:
    """Modele yalnizca gerekli ve anonimlestirilmis veriyi aktarir."""

    def __init__(self, database_path=VERITABANI_YOLU, client=None) -> None:
        self.database_path = database_path
        self.client = client or OllamaClient()

    def topic_answer(self, question):
        from kutuphane.services.topics import search
        if not question.strip() or len(question)>1500:
            return None
        from kutuphane.services.title_search import lookup
        return search(self.database_path, question) or lookup(self.database_path, question)

    def chat(self, question: str) -> str:
        result = self.topic_answer(question)
        if result:
            return result
        system_prompt, user_prompt = self.prepare_chat(question)
        return self.client.chat(system_prompt, user_prompt)

    def prepare_chat(self, question: str) -> tuple[str, str]:
        cleaned = question.strip()
        if not cleaned:
            raise AIError("Lutfen bir soru yazin.")
        if len(cleaned) > 1500:
            raise AIError("Soru en fazla 1500 karakter olabilir.")

        context = self._library_context()
        system_prompt = (
            "Sen bir okul kutuphanesi asistanisin. Turkce, acik ve kisa yanit ver. "
            "Yalnizca verilen KUTUPHANE VERISI kapsaminda kesin bilgi sun. "
            "Veride olmayan kitaplari kutuphanede varmis gibi soyleme. "
            "Kisisel veri isteme, tahmin etme veya uretme. Emin degilsen bunu belirt."
        )
        return (
            system_prompt,
            f"KUTUPHANE VERISI:\n{json.dumps(context, ensure_ascii=False)}\n\n"
            f"KULLANICI SORUSU:\n{cleaned}",
        )

    def recommend_for_student(self, student_number: str, limit: int = 5) -> str:
        system_prompt, user_prompt, books = self.prepare_recommendation(
            student_number, limit
        )
        answer = self.client.chat(system_prompt, user_prompt)
        return self.finish_recommendation(answer, books, limit)

    def prepare_recommendation(
        self, student_number: str, limit: int = 5
    ) -> tuple[str, str, list[dict]]:
        number = student_number.strip()
        if not number:
            raise AIError("Ogrenci numarasini yazin.")
        if len(number) > 30:
            raise AIError("Ogrenci numarasi gecersiz.")

        profile, books = self._anonymous_student_context(number)
        if not books:
            raise AIError("Kutuphane rafinda onerilebilecek kitap bulunmuyor.")

        system_prompt = (
            "Sen bir okul kutuphanesi kitap tavsiye asistanisin. Ogrencinin "
            "kisisel kimligini bilmiyorsun. Yalnizca verilen aday kitaplardan sec. "
            "Yaniti aciklama yapmadan JSON olarak ver: "
            '{"oneriler":[{"id":1,"neden":"kisa gerekce"}]}. '
            f"En fazla {limit} kitap sec. Adaylarda olmayan bir id kullanma."
        )
        user_prompt = (
            "ANONIM OGRENCI PROFILI:\n"
            + json.dumps(profile, ensure_ascii=False)
            + "\n\nMEVCUT ADAY KITAPLAR:\n"
            + json.dumps(books, ensure_ascii=False)
        )
        return system_prompt, user_prompt, books

    def finish_recommendation(
        self, answer: str, books: list[dict], limit: int = 5
    ) -> str:
        selected = self._validated_recommendations(answer, books, limit)
        used_fallback = not selected
        if not selected:
            selected = self._local_recommendations(books, limit)

        lines = ["Yapay zeka kitap onerileri:"]
        if used_fallback:
            lines.append(
                "Model yaniti katalogla eslesmedi. Guvenli yerel oneriler "
                "yalnizca mevcut kitaplardan hazirlandi."
            )
        for index, item in enumerate(selected, 1):
            book = item["book"]
            lines.append(
                f"{index}. {book['title']} - {book['author']} "
                f"(Raf: {book['shelf_number'] or '-'})\n   Neden: {item['reason']}"
            )
        lines.append("\nNot: Oneriler kaydedilmez; son karar kutuphane gorevlisinindir.")
        return "\n".join(lines)

    def _library_context(self) -> dict:
        with database_connection(self.database_path) as connection:
            summary = connection.execute(
                """
                SELECT COUNT(*) AS book_records,
                       COALESCE(SUM(total_quantity), 0) AS total_books,
                       COALESCE(SUM(available_quantity), 0) AS available_books
                FROM books WHERE is_active = 1
                """
            ).fetchone()
            active_loans = connection.execute(
                "SELECT COUNT(*) FROM loans WHERE status = 'borrowed'"
            ).fetchone()[0]
            overdue = connection.execute("SELECT COUNT(*) FROM overdue_loans").fetchone()[0]
            books = connection.execute(
                """
                SELECT id, title, author, category, shelf_number,
                       available_quantity
                FROM books
                WHERE is_active = 1 AND available_quantity > 0
                ORDER BY title COLLATE NOCASE LIMIT 120
                """
            ).fetchall()
        return {
            "ozet": {
                "kitap_kaydi": int(summary["book_records"]),
                "toplam_kitap": int(summary["total_books"]),
                "mevcut_kitap": int(summary["available_books"]),
                "aktif_odunc": int(active_loans),
                "geciken": int(overdue),
            },
            "mevcut_kitaplar": [dict(row) for row in books],
            "gizlilik": "Ogrenci adi, telefon, e-posta ve numara modele aktarilmadi.",
        }

    def _anonymous_student_context(self, student_number: str) -> tuple[dict, list[dict]]:
        with database_connection(self.database_path) as connection:
            student = connection.execute(
                """
                SELECT id, class_level, branch FROM students
                WHERE student_number = ? COLLATE NOCASE AND is_active = 1
                """,
                (student_number,),
            ).fetchone()
            if student is None:
                raise AIError("Bu numarayla aktif bir ogrenci bulunamadi.")
            history = connection.execute(
                """
                SELECT books.title, books.category
                FROM loans JOIN books ON books.id = loans.book_id
                WHERE loans.student_id = ?
                ORDER BY loans.loan_date DESC LIMIT 20
                """,
                (student["id"],),
            ).fetchall()
            books = connection.execute(
                """
                SELECT id, book_number, title, author, category, description,
                       shelf_number
                FROM books
                WHERE is_active = 1 AND available_quantity > 0
                ORDER BY title COLLATE NOCASE LIMIT 200
                """
            ).fetchall()
        profile = {
            "sinif": student["class_level"],
            "sube": student["branch"],
            "okuma_gecmisi": [dict(row) for row in history],
            "kisisel_veri": "aktarilmadi",
        }
        candidates = [dict(row) for row in books]
        for book in candidates:
            description = book.get("description") or ""
            book["description"] = description[:240]
        return profile, candidates

    @staticmethod
    def _validated_recommendations(answer: str, books: list[dict], limit: int) -> list[dict]:
        payload = AIService._extract_json(answer)
        if isinstance(payload, dict):
            items = (
                payload.get("oneriler")
                or payload.get("recommendations")
                or payload.get("kitaplar")
                or []
            )
        elif isinstance(payload, list):
            items = payload
        else:
            items = []

        allowed = {int(book["id"]): book for book in books}
        by_number = {
            AIService._normalize(book.get("book_number")): book
            for book in books
            if book.get("book_number")
        }
        by_title = {
            AIService._normalize(book.get("title")): book
            for book in books
            if book.get("title")
        }
        result = []
        seen = set()
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            book = None
            raw_id = item.get("id", item.get("kitap_id", item.get("book_id")))
            try:
                book = allowed.get(int(raw_id))
            except (TypeError, ValueError):
                pass
            if book is None:
                raw_number = item.get(
                    "kitap_no", item.get("book_number", item.get("numara"))
                )
                book = by_number.get(AIService._normalize(raw_number))
            if book is None:
                raw_title = item.get(
                    "kitap_adi", item.get("title", item.get("ad"))
                )
                book = by_title.get(AIService._normalize(raw_title))
            if book is None or int(book["id"]) in seen:
                continue
            book_id = int(book["id"])
            seen.add(book_id)
            reason = str(
                item.get("neden")
                or item.get("reason")
                or "Ilgi alanlarina uygun olabilir."
            ).strip()
            result.append({"book": book, "reason": reason[:240]})
            if len(result) >= limit:
                break

        # Model JSON yerine duz metin dondururse katalogdaki tam kitap adi veya
        # kitap numarasi gecen kayitlari yine guvenli bicimde eslestir.
        if not result:
            normalized_answer = AIService._normalize(answer)
            for book in books:
                title = AIService._normalize(book.get("title"))
                number = AIService._normalize(book.get("book_number"))
                if (title and title in normalized_answer) or (
                    number and number in normalized_answer
                ):
                    result.append(
                        {
                            "book": book,
                            "reason": "Yapay zeka yanitinda bu katalog kitabi belirtildi.",
                        }
                    )
                    if len(result) >= limit:
                        break
        return result

    @staticmethod
    def _extract_json(answer: str):
        """Kod blogu veya aciklama icindeki ilk gecerli JSON degerini bulur."""
        decoder = json.JSONDecoder()
        for index, character in enumerate(answer):
            if character not in "[{":
                continue
            try:
                payload, _ = decoder.raw_decode(answer[index:])
                return payload
            except json.JSONDecodeError:
                continue
        return None

    @staticmethod
    def _normalize(value) -> str:
        text = unicodedata.normalize("NFKD", str(value or "").casefold())
        text = "".join(character for character in text if not unicodedata.combining(character))
        return re.sub(r"[^a-z0-9]+", " ", text).strip()

    @staticmethod
    def _local_recommendations(books: list[dict], limit: int) -> list[dict]:
        """Model bicimi bozulsa bile yalnizca mevcut katalogdan sonuc verir."""
        ordered = sorted(
            books,
            key=lambda book: (
                AIService._normalize(book.get("category")),
                AIService._normalize(book.get("title")),
                int(book.get("id", 0)),
            ),
        )
        return [
            {
                "book": book,
                "reason": "Kutuphane katalogunda kayitli ve su anda mevcut.",
            }
            for book in ordered[: max(1, limit)]
        ]
