import tempfile, unittest
from pathlib import Path
from kutuphane.database import initialize_database
from kutuphane.services import AIService, CatalogService

class Topics(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db=Path(tmp.name)/'test.db'
        initialize_database(db)
        self.service=AIService(db)
        self.c=CatalogService(db)
        for i,(t,a) in enumerate([("Beyaz Diş","Jack London"),("Hayvan Çiftliği","George Orwell"),("Kürk Mantolu Madonna","Sabahattin Ali"),("Vahşetin Çağrısı","Jack London")]):
            self.c.create_book(dict(book_number=str(i),title=t,author=a))
    def test_animals(self):
        for question in ["Hayvanlarla ilgili kitap varmı","Hayvanlar hakkında kitap var mı?", "Konu: hayvanlar"]:
            direct,other=self.service.topic_answer(question).split("Dolaylı")
            self.assertIn("Beyaz Diş",direct)
            self.assertIn("Vahşetin Çağrısı",direct)
            self.assertIn("Hayvan Çiftliği",other)
            self.assertNotIn("Madonna",direct+other)
    def test_new(self):
        self.assertNotIn("Beyaz Diş",self.service.topic_answer("Konu: zooloji"))
        self.c.create_book(dict(book_number="A",title="Test",author="Yazar",description="Konular: zooloji, biyoloji"))
        self.assertIn("Test",self.service.topic_answer("Konu: zooloji"))
