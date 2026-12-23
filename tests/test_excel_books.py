import unittest, tempfile
from pathlib import Path
from openpyxl import Workbook
from kutuphane.database import initialize_database
from kutuphane.services.data_transfer_service import DataTransferService, DataTransferError

class ExcelBooks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"liste.xlsx"
        db=self.path.with_suffix(".db")
        initialize_database(db)
        self.d=DataTransferService(db)
        self.w=Workbook()
        self.s=self.w.create_sheet("Kitaplar")
        self.s.append(["Okul kitap listesi"])
        self.s.append(["YAZAR","KİTAP ADI","Demirbaş No"])
        self.s.append(["Orhan Veli","Şiirler",42])
        self.s["C3"].number_format="0000"
    def run_import(self):
        self.w.save(self.path)
        return self.d.import_books(self.path)
    def test_sheet(self):
        self.assertEqual(self.run_import()["imported"],1)
        book=self.d.catalog.list_books()[0]
        self.assertEqual(book["book_number"],"0042")
        self.assertEqual(book["total_quantity"],1)
        self.assertIsNone(book["isbn"])
        self.assertEqual(len(self.run_import()["errors"]),1)
    def test_skip(self):
        self.s.append([None,"Test",43])
        self.assertIn("Satır 4", self.run_import()["errors"][0])
    def test_multiple(self):
        self.w.active.append(["Kitap No","Eser adı","Yazarı"])
        with self.assertRaises(DataTransferError): self.run_import()
    def test_roundtrip(self):
        self.run_import()
        self.d.export_books(self.path)
        self.assertEqual(len(self.d.import_books(self.path)["errors"]),1)
