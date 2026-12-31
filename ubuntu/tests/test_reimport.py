import tempfile,unittest
from pathlib import Path
from openpyxl import Workbook
from kutuphane.services import CatalogService,DataTransferService,DataTransferError
from kutuphane.database import initialize_database,transaction
from test_student_deletion_privacy import student_data

class RestoreTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.db=Path(t.name)/"demo.db"
        initialize_database(self.db)
        self.c=CatalogService(self.db)
        self.d=DataTransferService(self.db)
        self.id=self.c.create_book(dict(book_number="B1",title="İzafiyet",author="Yazar",isbn="123",total_quantity=2))
        self.c.deactivate_book(self.id)
    def run_import(self,title="İzafiyet",isbn="",confirm=None):
        w=Workbook()
        w.active.append(["Kitap No","Kitap Adı","Yazar","Raf","ISBN"])
        w.active.append(["B1",title,"Yazar","A-1",isbn])
        f=self.db.with_suffix(".xlsx")
        w.save(f)
        return self.d.import_books(f,confirm_restore=confirm)
    def loan(self,status):
        sid=self.c.create_student(student_data())
        with transaction(self.db) as con:
            con.execute("INSERT INTO loans(student_id,book_id,due_date,status,return_date) VALUES(?,?,CURRENT_DATE,?,CASE WHEN ?='returned' THEN CURRENT_DATE END)",(sid,self.id,status,status))
    def test_history(self):
        self.loan("returned")
        self.assertEqual(self.run_import(confirm=lambda n:n==1)["restored"],1)
        book=self.c.get_book(self.id)
        self.assertEqual((book["shelf_number"],book["isbn"],book["total_quantity"]),("A-1","123",2))
        with transaction(self.db) as con:
            self.assertEqual(con.execute("SELECT book_id FROM loans").fetchone()[0],self.id)
        self.assertEqual(self.run_import()["imported"],0)
    def test_decline(self):
        with self.assertRaises(DataTransferError): self.run_import(confirm=lambda n:False)
        self.assertFalse(self.c.list_books())
    def test_other(self):
        self.assertEqual(self.run_import(title="Diğer")["imported"],0)
        self.assertEqual(self.run_import(isbn="456")["imported"],0)
    def test_protected(self):
        self.loan("borrowed")
        self.assertEqual(self.run_import()["imported"],0)
