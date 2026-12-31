from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from openpyxl import Workbook
import os,time
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from kutuphane.ui.student_import import StudentProgress
from kutuphane.services import DataTransferService,DataTransferError
from kutuphane.database import initialize_database

class StudentBatch(TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.db=Path(t.name)/"test.db"
        initialize_database(self.db)
        self.d=DataTransferService(self.db)
        self.f=self.db.with_suffix(".xlsx")
        w=Workbook()
        w.active.append(list(self.d.STUDENT_HEADERS[:5]))
        for i in range(50):
            w.active.append([str(i+1),"Örnek","Test",9,"A"])
        w.active.append(["99",None,"Test",9,"A"])
        w.save(self.f)
    def test_duplicates(self):
        r=self.d.import_students(self.f)
        self.assertEqual((r["imported"],len(r["errors"])),(50,1))
        self.assertEqual(self.d.import_students(self.f)["duplicates"],50)
    def test_rollback(self):
        def fail(text,i,n):
            if i==20: raise RuntimeError()
        with self.assertRaises(RuntimeError):
            self.d.import_students(self.f,fail)
        self.assertFalse(self.d.catalog.list_students())
    def test_responsive(self):
        app=QApplication.instance() or QApplication([])
        ticks=[]
        timer=QTimer()
        timer.timeout.connect(lambda:ticks.append(1))
        timer.start(20)
        def slow(*a,**kw):
            time.sleep(.35)
        with patch("kutuphane.ui.student_import.Backups.save",slow):
            r=StudentProgress(None,self.d,self.f).run_import()
        timer.stop()
        self.assertEqual(r["imported"],50)
        self.assertGreater(len(ticks),4)
