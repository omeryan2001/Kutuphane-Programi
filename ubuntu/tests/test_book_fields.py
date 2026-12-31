"""All book-register search fields and selecting actual values."""
import os
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from kutuphane.database import initialize_database
from kutuphane.models import SessionUser
from kutuphane.services import CatalogService
from kutuphane.ui.kitaplar_penceresi import KitaplarPenceresi
from kutuphane.dewey import CLASSES

class BookFields(unittest.TestCase):
    def test_every_field_and_selected_value(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.db";initialize_database(path)
            service=CatalogService(path)
            rows=[
                ("1","Çalıkuşu","Reşat Nuri Güntekin","978-1-2345","895","A-1"),
                ("2","Çalıkuşu Üzerine","Başka Yazar","978-9-9999","895","A-10"),
                ("3","Kozmos","Carl Sagan","97812346","520","A 1"),
                ("4","Çalıkuşu","Reşat Nuri Güntekin","978-1-2345","895","B-2"),
                ("5","Pasif Eser","Silinmiş Yazar","97800000","000","Z-9"),
                ("6","Rafsız","Diğer","","",""),
            ]
            for no,title,author,isbn,category,shelf in rows:
                i=service.create_book(dict(book_number=no,title=title,author=author,isbn=isbn,category=category,shelf_number=shelf))
                if no=="5":service.deactivate_book(i)
            w=KitaplarPenceresi(SessionUser(1,"admin","Test","admin"),service)
            try:
                w.show();app.processEvents()
                def ids():return {row["book_number"] for row in w.books}
                def field(value):
                    w.search_field.setCurrentIndex(w.search_field.findData(value))
                def pick(value):
                    index=w.search_value.findText(value)
                    self.assertGreater(index,0,value)
                    w.search_value.setCurrentIndex(index)
                    app.processEvents()
                self.assertEqual(ids(),{"1","2","3","4","6"})
                w.search_text.setText("calikusu");self.assertEqual(ids(),{"1","2","4"})
                w.search_text.clear()
                for key,value,expected in [
                    ("title","Çalıkuşu",{"1","4"}),
                    ("author","Reşat Nuri Güntekin",{"1","4"}),
                    ("isbn","978-1-2345",{"1","4"}),
                    ("category",CLASSES[8],{"1","2","4"}),
                    ("shelf_number","A-1",{"1","3"}),
                ]:
                    field(key);pick(value)
                    self.assertEqual(ids(),expected,key)
                    self.assertEqual(w.table.rowCount(),len(expected))
                    self.assertEqual(w.search_text.text(),value)
                    self.assertTrue(w.filtered_button.isEnabled())
                    self.assertFalse(w.all_button.isEnabled())
                    w.search_value.setCurrentIndex(0)
                    self.assertEqual(ids(),{"1","2","3","4","6"})
                field("shelf_number")
                self.assertEqual(w.search_value.findText("Z-9"),-1)
                for label in ("A-1","a1","A – 1","A 1"):
                    w.search_text.setText(label);self.assertEqual(ids(),{"1","3"})
                w.search_text.setText("A-10");self.assertEqual(ids(),{"2"})
                w.search_text.setText("Z-9");self.assertEqual(ids(),set())
                w.search_value.activated.emit(0);self.assertEqual(len(ids()),5)
                field("isbn");w.search_text.setText("97812345");self.assertEqual(ids(),{"1","4"})
                w.search_text.clear();field("category");pick("Kategorisiz");self.assertEqual(ids(),{"6"})
                field("all");self.assertEqual(len(ids()),5)
                self.assertTrue(w.all_button.isEnabled())
                self.assertEqual(len(service.list_books()),5)
            finally:
                w.close()
