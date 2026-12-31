import unittest, tempfile, json
from pathlib import Path
from kutuphane.services.catalog_service import CatalogService
from kutuphane.services.cloud_catalog import snapshot
from kutuphane.database import initialize_database
from kutuphane.dewey import CLASSES, EMPTY, main_class

class DeweyTests(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(len(CLASSES),10)
        for i,name in enumerate(CLASSES):
            self.assertEqual(main_class(name),name)
            self.assertEqual(main_class(str(i)+"23.45"),name)
        for x in (None,"","Roman","2027"):
            self.assertEqual(main_class(x),EMPTY)

    def test_search_and_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"library.db"
            initialize_database(path)
            service=CatalogService(path)
            for i,name in enumerate(CLASSES):
                service.create_book(dict(book_number=str(i+1),title="Deneme "+str(i),author="Yazar",category=name,total_quantity=1))
                self.assertEqual(len(service.list_books(name[:3],"category")),1)
            self.assertEqual({row[3] for row in json.loads(snapshot(path))},set(CLASSES))
