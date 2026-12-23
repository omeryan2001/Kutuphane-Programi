import json
import tempfile
import unittest
from pathlib import Path

from kutuphane.database import initialize_database
from kutuphane.services import AIError, AIService, CatalogService


class FakeClient:
    def __init__(self, answer="Katalog ozeti") -> None:
        self.answer = answer
        self.calls = []

    def chat(self, system_prompt, user_prompt):
        self.calls.append((system_prompt, user_prompt))
        return self.answer


class AIServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "ai.db"
        initialize_database(self.database)
        catalog = CatalogService(self.database)
        self.book_id = catalog.create_book(
            {
                "book_number": "K-1",
                "title": "Denizler Altinda Yirmi Bin Fersah",
                "author": "Jules Verne",
                "publisher": "Ornek",
                "isbn": "9780000000001",
                "category": "Bilim Kurgu",
                "publication_year": 1870,
                "shelf_number": "A-1",
                "total_quantity": 1,
                "description": "Bir denizalti macerasi",
            }
        )
        self.student_id = catalog.create_student(
            {
                "student_number": "1234",
                "first_name": "Gizli",
                "last_name": "Ogrenci",
                "class_level": "9",
                "branch": "A",
                "phone": "05550000000",
                "email": "gizli@example.com",
                "registration_date": "2026-08-20",
            }
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_chat_context_does_not_include_personal_student_data(self):
        client = FakeClient()
        service = AIService(self.database, client)
        service.chat("Hangi kitaplar mevcut?")
        prompt = client.calls[0][1]
        self.assertNotIn("Gizli", prompt)
        self.assertNotIn("05550000000", prompt)
        self.assertNotIn("gizli@example.com", prompt)
        self.assertNotIn("1234", prompt)
        self.assertIn("Denizler Altinda", prompt)

    def test_recommendation_only_accepts_available_catalog_ids(self):
        answer = json.dumps(
            {
                "oneriler": [
                    {"id": 99999, "neden": "Uydurma"},
                    {"id": self.book_id, "neden": "Bilim kurgu ilgisine uygun"},
                ]
            }
        )
        service = AIService(self.database, FakeClient(answer))
        result = service.recommend_for_student("1234")
        self.assertIn("Jules Verne", result)
        self.assertNotIn("Uydurma", result)

    def test_student_number_is_not_sent_to_model(self):
        client = FakeClient(
            json.dumps({"oneriler": [{"id": self.book_id, "neden": "Uygun"}]})
        )
        service = AIService(self.database, client)
        service.recommend_for_student("1234")
        self.assertNotIn("1234", client.calls[0][1])
        self.assertNotIn("Gizli", client.calls[0][1])

    def test_unknown_student_is_rejected_before_model_call(self):
        client = FakeClient()
        service = AIService(self.database, client)
        with self.assertRaises(AIError):
            service.recommend_for_student("yok")
        self.assertEqual(client.calls, [])

    def test_invalid_model_answer_uses_safe_catalog_fallback(self):
        service = AIService(self.database, FakeClient("Baska bir kitap oneriyorum."))
        result = service.recommend_for_student("1234")
        self.assertIn("guvenli yerel oneriler", result.lower())
        self.assertIn("Denizler Altinda", result)

    def test_recommendation_accepts_book_number(self):
        answer = json.dumps(
            {"oneriler": [{"kitap_no": "K-1", "neden": "Uygun bir macera"}]}
        )
        result = AIService(self.database, FakeClient(answer)).recommend_for_student(
            "1234"
        )
        self.assertIn("Uygun bir macera", result)
        self.assertNotIn("guvenli yerel oneriler", result.lower())

    def test_recommendation_accepts_title_in_json(self):
        answer = json.dumps(
            {
                "recommendations": [
                    {
                        "title": "Denizler Altinda Yirmi Bin Fersah",
                        "reason": "Bilim kurgu klasigi",
                    }
                ]
            }
        )
        result = AIService(self.database, FakeClient(answer)).recommend_for_student(
            "1234"
        )
        self.assertIn("Bilim kurgu klasigi", result)

    def test_plain_text_catalog_title_is_accepted(self):
        answer = "Denizler Altinda Yirmi Bin Fersah kitabini oneriyorum."
        result = AIService(self.database, FakeClient(answer)).recommend_for_student(
            "1234"
        )
        self.assertIn("Denizler Altinda", result)
        self.assertNotIn("guvenli yerel oneriler", result.lower())


if __name__ == "__main__":
    unittest.main()
