import os, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox
from kutuphane.ui.odunc_pencereleri import OduncVermePenceresi, IadePenceresi, GecikenKitaplarPenceresi
from kutuphane.ui.kitaplar_penceresi import KitaplarPenceresi
from kutuphane.services import CatalogService, AuthService, ReportService, LoanService, DataTransferService
from kutuphane.database import initialize_database, transaction
from test_student_deletion_privacy import student_data
from openpyxl import load_workbook

class Shelves(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/'test.db'
        initialize_database(self.db)
        self.u=AuthService(self.db).create_initial_admin("admin","Test Yönetici","TestOnly!123")
        self.c=CatalogService(self.db)
        self.l=LoanService(self.db)
        self.sid=self.c.create_student(student_data())
        for i,s in enumerate(["A-1","A-10",""]):
            self.c.create_book(dict(book_number=str(i+1),title=f"Eser {i}",author="Test",shelf_number=s))

    def test_filters(self):
        w=KitaplarPenceresi(self.u,self.c)
        w.search_field.setCurrentText("Raf numarası")
        w.search_text.setText("a-1")
        self.assertEqual(w.table.rowCount(),1)
        self.assertEqual(w.table.item(0,7).text(),"A-1")
        self.assertEqual(len(ReportService(self.db).global_search("A-1")["books"]),1)
        w.close()
        w=OduncVermePenceresi(self.u,self.l)
        w.book_search.setText("A-1")
        self.assertEqual(w.book_combo.count(),1)
        self.assertIn("A-1",w.location.text())
        w.book_search.setText("Eser 2")
        self.assertIn("Belirtilmemiş",w.location.text())
        w.book_search.setText("xyz")
        self.assertNotIn("A-1",w.location.text())
        w.close()

    def test_return(self):
        self.l.create_loan(self.sid,1,date.today()-timedelta(days=5),date.today()-timedelta(days=2),self.u)
        self.assertEqual(self.l.list_book_choices("A-1"),[])
        w=IadePenceresi(self.u,self.l)
        w.search.setText("A-1")
        g=GecikenKitaplarPenceresi(self.l)
        for view in [w,g]:
            self.assertEqual(view.table.item(0,5).text(),"A-1")
        d=DataTransferService(self.db)
        for export in [d.export_active_loans,d.export_overdue_loans]:
            path=export(self.db.with_suffix(".xlsx"))
            self.assertEqual(load_workbook(path).active["F2"].value,"A-1")
        with transaction(self.db) as con:
            con.execute("UPDATE books SET shelf_number='B-8' WHERE id=1")
        w.table.selectRow(0)
        with patch.object(QMessageBox,"information") as info:
            w._return_selected()
            text=info.call_args.args[2]
            for item in ["Eser 0","B-8","2 gün"]:
                self.assertIn(item,text)
        self.assertEqual(self.l.list_active_loans(),[])
        w.close()
        g.close()
