import tempfile, unittest
from datetime import datetime, timedelta
from pathlib import Path
from kutuphane.services.backups import Backups, DataTransferError, DataTransferService
from kutuphane.services import CatalogService
from kutuphane.database import initialize_database

class BackupTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=self.root/"kutuphane.db"
        initialize_database(self.db)
        self.b=Backups(self.db)
        self.now=datetime(2026,12,23,8)
    def test_retention(self):
        old=self.b.save("gunluk",self.now-timedelta(days=30))
        keep=self.b.save("kapanis",self.now-timedelta(days=29))
        manual=self.b.save("manuel",destination=self.root/"elle.db")
        other=self.b.folder/"benim.db"
        other.touch()
        today=self.b.save("gunluk",self.now)
        self.assertEqual(today,self.b.save("gunluk",self.now+timedelta(hours=3)))
        self.assertFalse(old.exists())
        self.assertTrue(all(p.exists() for p in (keep,manual,other)))
    def test_usb(self):
        folder=self.root/"USB Örnek #1"
        folder.mkdir()
        p=self.b.save("usb",destination=folder)
        DataTransferService._validate_database(p)
        self.assertIn("USB",self.b.status())
        with self.assertRaises(DataTransferError):
            self.b.save("usb",destination=self.root/"eksik")
    def test_restore(self):
        c=CatalogService(self.db)
        p=self.b.save("kitap")
        c.create_book(dict(title="Test",author="Yazar",book_number="1"))
        q=self.b.save("ogrenci")
        r=self.b.save("kapanis")
        self.assertEqual(len(CatalogService(r).list_books()),1)
        self.assertEqual(len(CatalogService(q).list_books()),1)
        DataTransferService(self.db).restore_database(p)
        self.assertEqual(len(c.list_books()),0)
    def test_corrupt(self):
        p=self.b.save("gunluk",self.now)
        p.write_bytes(b'bad')
        q=self.b.save("gunluk",self.now+timedelta(minutes=1))
        self.assertNotEqual(p,q)
        DataTransferService._validate_database(q)
    def test_failure(self):
        old=self.b.save("gunluk",self.now-timedelta(days=40))
        self.db.rename(self.root/"moved")
        with self.assertRaises(DataTransferError):
            self.b.save("gunluk",self.now)
        self.assertTrue(old.exists())
