import json, tempfile, unittest, os
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from kutuphane.services import usb
from kutuphane.database import initialize_database
from kutuphane.services.backups import DataTransferService

class TestUsb(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name)
        self.dest=base/"USB Bellek"
        self.dest.mkdir()
        self.service=usb.Backups(base/"source.db")
        initialize_database(self.service.db)
        st=self.dest.stat()
        self.drive=usb.Drive(self.dest,"KIOXIA",("sda2","abcd",st.st_dev,st.st_ino),2**35,2**34,False)

    def test_paths(self):
        paths=["/run/media/omer/KIOXIA","/media/omer/Yedek 2","/mnt/USB"]
        tree=[dict(name="sda",tran="usb",children=[
            dict(name="sda1",label="EFI",mountpoints=["/media/omer/EFI"]),
            dict(name="sda2",label="KIOXIA",mountpoints=paths+["/",None])]),
            dict(name="nvme",tran="nvme",mountpoints=["/media/omer/HDD"])]
        with patch.object(usb.subprocess,'check_output',return_value=json.dumps(dict(blockdevices=tree))),patch.object(Path,'is_mount',return_value=True),patch.object(Path,'stat',return_value=self.dest.stat()),patch.object(os,"statvfs",return_value=os.statvfs(self.dest)):
            self.assertEqual([str(x.path) for x in usb.scan()],paths)

    def test_written_file(self):
        with patch.object(usb,"scan",return_value=[self.drive]):
            p=usb.write_verified(self.drive,self.service)
            self.assertEqual(p.parent,self.dest)
            self.assertTrue(p.name.startswith("KTP_USB_"))
            DataTransferService._validate_database(p)

    def test_disconnected_or_readonly_or_full(self):
        for current in ([],[replace(self.drive,identity=('changed',))],[replace(self.drive,readonly=True)],[replace(self.drive,free=0)]):
            with patch.object(usb,"scan",return_value=current),self.assertRaises(usb.DataTransferError):
                usb.write_verified(self.drive,self.service)
        self.assertFalse(list(self.dest.iterdir()))

    def test_bad_output(self):
        original=self.service._snapshot
        def bad(dest):
            original(dest)
            dest.write_bytes(b"bad")
            return dest
        with patch.object(usb,"scan",return_value=[self.drive]),patch.object(self.service,"_snapshot",bad),self.assertRaises(usb.DataTransferError):
            usb.write_verified(self.drive,self.service)
        self.assertFalse((self.service.root/".usb").exists())

    def test_restore_verified(self):
        from kutuphane.services import CatalogService
        catalog = CatalogService(self.service.db)
        catalog.create_book(dict(title='Örnek',author='Test',book_number='01'))
        with patch.object(usb,'scan',return_value=[self.drive]):
            p=usb.write_verified(self.drive,self.service)
            catalog.create_book(dict(title='Başka',author='Test',book_number='02'))
            safety=usb.restore_from_usb(replace(self.drive,readonly=True),p,DataTransferService(self.service.db))
        self.assertEqual(len(catalog.list_books()),1)
        self.assertEqual(len(CatalogService(safety).list_books()),2)

    def test_refuse_bad_restore(self):
        p=self.dest/'broken.db'
        p.write_bytes(b'bad')
        before=self.service.db.read_bytes()
        for drives,file in (([],p),([self.drive],p),([self.drive],self.service.db)):
            with patch.object(usb,'scan',return_value=drives),self.assertRaises(usb.DataTransferError):
                usb.restore_from_usb(self.drive,file,DataTransferService(self.service.db))
            self.assertEqual(before,self.service.db.read_bytes())
