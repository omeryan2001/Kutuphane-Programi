import tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtCore import QItemSelectionModel
from kutuphane.models import SessionUser
from kutuphane.ui.kitaplar_penceresi import KitaplarPenceresi
from kutuphane.database import initialize_database,transaction
from kutuphane.services.book_removal import plan,apply_removal,Backups,CatalogError
from kutuphane.services import CatalogService,DataTransferError,DataTransferService
from test_student_deletion_privacy import student_data

class Bulk(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"test.db"
        initialize_database(self.db)
        self.c=CatalogService(self.db)
        for n in range(3):
            self.c.create_book(dict(title="Test" if n<2 else "Farklı",author="A",book_number=str(n),total_quantity=2))
        self.admin=SessionUser(1,"a","A","admin")
        self.app=QApplication.instance() or QApplication([])
        self.w=KitaplarPenceresi(self.admin,self.c)
        self.addCleanup(self.w.close)
        for key in ("information","warning","question"):
            mock=patch.object(QMessageBox,key,return_value=QMessageBox.StandardButton.Yes)
            setattr(self,key,mock.start())
            self.addCleanup(mock.stop)
    def test_selection(self):
        m=self.w.table.selectionModel()
        for n in [0,2]:
            m.select(self.w.table.model().index(n,0),QItemSelectionModel.Select|QItemSelectionModel.Rows)
        self.w.selected_button.click()
        self.assertEqual(self.question.call_count,2)
        self.assertEqual(len(self.c.list_books()),1)
    def test_filtered(self):
        self.w.search_text.setText("Test")
        self.assertFalse(self.w.all_button.isEnabled())
        self.w.filtered_button.click()
        self.assertEqual([b["title"] for b in self.c.list_books()],["Farklı"])
    def test_cancel(self):
        self.question.side_effect=[QMessageBox.StandardButton.Yes,QMessageBox.StandardButton.No]
        self.w.all_button.click()
        self.assertEqual(len(self.c.list_books()),3)
        self.assertFalse(Backups(self.db).root.exists())
    def test_failed_backup(self):
        with patch.object(Backups,"save",side_effect=DataTransferError("test")):
            self.w.all_button.click()
        self.warning.assert_called_once()
        self.assertEqual(len(self.c.list_books()),3)
    def test_role(self):
        with self.assertRaises(CatalogError):
            plan(self.db,SessionUser(2,"l","L","librarian"),self.c.list_books())
    def test_history(self):
        sid=self.c.create_student(student_data())
        with transaction(self.db) as con:
            con.execute("INSERT INTO loans(student_id,book_id,due_date) VALUES (?,1,CURRENT_DATE)",(sid,))
            con.execute("INSERT INTO loans(student_id,book_id,due_date,return_date,status) VALUES (?,2,CURRENT_DATE,CURRENT_DATE,'returned')",(sid,))
        self.w.all_button.click()
        self.assertEqual([b["id"] for b in self.c.list_books()],[1])
        with transaction(self.db) as con:
            self.assertEqual(con.execute("select count(*) from loans").fetchone()[0],2)
        file=next(Backups(self.db).root.glob("kitap_silme*.db"))
        DataTransferService(self.db).restore_database(file)
        self.assertEqual(len(self.c.list_books()),3)
    def test_changed(self):
        books=self.c.list_books()
        approved=plan(self.db,self.admin,books)
        self.c.deactivate_book(1)
        with self.assertRaises(CatalogError):
            apply_removal(self.db,self.admin,books,approved)
        self.assertEqual(len(self.c.list_books()),2)
