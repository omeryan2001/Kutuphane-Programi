import tempfile,unittest,os,sqlite3
from unittest.mock import patch
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop,QTimer
from kutuphane.services import CatalogService
from kutuphane.database import initialize_database
from kutuphane.ui.ogrenciler_penceresi import OgrencilerPenceresi
from kutuphane.models import SessionUser
from test_student_deletion_privacy import student_data

class StudentLookup(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db=Path(tmp.name)/"test.db"
        initialize_database(db)
        self.c=CatalogService(db)
        self.c.create_student(dict(student_data(),first_name="İPEK",last_name="IŞIK"))
    def test_queries(self):
        for q in ["i","ipek","ışık","ipek isik","1001","10-A","10/A","10 a","A"]:
            self.assertEqual(len(self.c.list_students(q)),1,q)
        self.assertFalse(self.c.list_students("12/B"))
    def test_refresh(self):
        app=QApplication.instance() or QApplication([])
        w=OgrencilerPenceresi(SessionUser(1,"admin","Test","admin"),self.c)
        w.table.selectRow(0)
        w.search_text.setText("olmayan")
        self.assertEqual(w.selected_ids(),[])
        loop=QEventLoop()
        QTimer.singleShot(300,loop.quit)
        loop.exec()
        self.assertEqual(w.table.rowCount(),0)
        with patch.object(self.c,"list_students",side_effect=sqlite3.OperationalError("test")):
            w.refresh()
            self.assertIn("başarısız",w.result_count.text())
        w.search_text.clear()
        w.refresh()
        self.assertEqual(w.table.rowCount(),1)
        w.close()
