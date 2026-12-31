"""Stable 3 regression tests against isolated local data."""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from PySide6.QtWidgets import QApplication
from kutuphane.database import initialize_database, transaction
from kutuphane.services import CatalogService, LoanService, ReportService, DataTransferService, AuthService
from kutuphane.services.loan_service import LoanError
from kutuphane.ui.arama_penceresi import AramaPenceresi
from kutuphane.ui.odunc_pencereleri import OduncVermePenceresi
from openpyxl import load_workbook

class Stable3(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p = Path(self.temp.name)/"test.db"
        initialize_database(self.p)
        self.c = CatalogService(self.p)
        self.r = ReportService(self.p)
        self.l = LoanService(self.p)
        self.d = DataTransferService(self.p)
        self.u = AuthService(self.p).create_initial_admin("admin","Test","TestOnly!123")
        self.sid = self.c.create_student(dict(student_number="001",first_name="Çağla",last_name="Şahin",class_level="10",branch="A"))
        self.bid = self.c.create_book(dict(book_number="K-001",title="Çalıkuşu",author="Örnek Yazar",publisher="Deneme Yayınevi",isbn="978-975-123-456-7",category="800",publication_year=2020,shelf_number="A-1",description="Özel açıklama"))
        self.other = self.c.create_book(dict(book_number="K-002",title="Başka eser",author="Başka yazar",shelf_number="A-10"))
    def assert_book(self,q):
        self.assertEqual([b["id"] for b in self.c.list_books(q)],[self.bid],q)
        self.assertEqual([b["id"] for b in self.r.global_search(q)["books"]],[self.bid],q)
        self.assertEqual([b["id"] for b in self.l.list_book_choices(q)],[self.bid],q)
    def test_shelves(self):
        for q in ["A-1","A1","A – 1","A 1"]:
            self.assert_book(q)
    def test_isbn(self):
        for q in ["9789751234567","978-975-123-456-7"]:
            self.assert_book(q)
    def test_all_fields(self):
        for q in ["calikusu","Deneme Yayinevi","2020","Ozel aciklama","800 – Edebiyat","Edebiyat"]:
            self.assert_book(q)
    def test_student(self):
        for q in ["çağla","Cagla Sahin","Çağla Şahin","10-A","10/A","001"]:
            for rows in (self.c.list_students(q),self.r.global_search(q)["students"],self.l.list_student_choices(q)):
                self.assertEqual([s["id"] for s in rows],[self.sid],q)
        for special in ("%","_"):
            self.assertFalse(self.r.global_search(special)["students"])
            self.assertFalse(self.l.list_student_choices(special))
        app=QApplication.instance() or QApplication([])
        w=OduncVermePenceresi(self.u,self.l)
        w.student_search.setText("çağla şahin")
        self.assertEqual(w.student_combo.count(),1)
        w.close()
    def test_no_global_limit(self):
        with transaction(self.p) as db:
            db.executemany("INSERT INTO books(book_number,title,author,total_quantity,available_quantity) VALUES(?,?,?,1,1)",[(f"X{i}",f"Ortak Başlık {i:04}","Test") for i in range(250)])
            db.executemany("INSERT INTO students(student_number,first_name,last_name,class_level,branch,registration_date) VALUES(?,?,?,?,?,?)",[(f"N{i}","Ortak Başlık","Test","9","A",date.today().isoformat()) for i in range(250)])
        app=QApplication.instance() or QApplication([])
        w=AramaPenceresi(self.r,"Ortak Başlık")
        self.assertEqual((w.books.rowCount(),w.students.rowCount()),(250,250))
        self.assertIn("500",w.result_label.text())
        w.close()
    def test_excel_text(self):
        self.c.create_book(dict(book_number="F-1",title="=1+1",author="#N/A",description="=2+2"))
        ws=load_workbook(self.d.export_books(self.p.with_suffix(".xlsx"))).active
        row=next(row for row in ws.iter_rows(min_row=2) if row[0].value=="F-1")
        for col,val in [(1,"=1+1"),(2,"#N/A"),(10,"=2+2")]:
            self.assertEqual((row[col].data_type,row[col].value),("s",val))
        self.assertEqual(row[8].data_type,"n")
    def test_future_date(self):
        future=date.today()+timedelta(days=1)
        with self.assertRaises(LoanError):
            self.l.create_loan(self.sid,self.bid,future,future,self.u)
        self.assertEqual(self.c.get_book(self.bid)["available_quantity"],1)
        self.assertFalse(self.l.list_active_loans())
    def test_return_search(self):
        self.l.create_loan(self.sid,self.bid,date.today(),date.today(),self.u)
        for q in ["A1","Cagla Sahin","9789751234567","10-A","Edebiyat"]:
            self.assertEqual(len(self.l.list_active_loans(q)),1,q)
