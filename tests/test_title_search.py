from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from kutuphane.database import initialize_database
from kutuphane.services import AIService, CatalogService, ReportService, LoanService

class TitleSearch(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"demo.db"
        initialize_database(self.db)
        self.c=CatalogService(self.db)
        self.id=self.c.create_book(dict(book_number="KTP-00003",title="Tanrı ve Çoklu Evren",author="Victor J. Stenger"))
    def test_search(self):
        for q in ["tanrı ve çoklu evren","TANRI VE ÇOKLU EVREN","tanri ve coklu evren","çoklu   evren"]:
            self.assertEqual(self.c.list_books(q,"title")[0]["id"],self.id)
            self.assertEqual(ReportService(self.db).global_search(q)["books"][0]["id"],self.id)
            self.assertEqual(LoanService(self.db).list_book_choices(q)[0]["id"],self.id)
            self.assertIn("KTP-00003",AIService(self.db).chat(q+" var mı?"))
    def test_inactive(self):
        self.c.deactivate_book(self.id)
        self.assertFalse(self.c.list_books("çoklu"))
        self.assertNotIn("KTP-00003",AIService(self.db).chat("Tanrı ve Çoklu Evren var mı?"))
    def test_literal(self):
        self.assertFalse(self.c.list_books("%"))
        self.assertFalse(self.c.list_books("_"))
