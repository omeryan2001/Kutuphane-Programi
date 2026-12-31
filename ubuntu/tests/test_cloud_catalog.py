import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from kutuphane.database import initialize_database, transaction
from kutuphane.services import cloud_catalog as c


class CloudCatalog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.db = root / 'test.db'
        paths = patch.multiple(c, ROOT=root, VERITABANI_YOLU=self.db, KEY=root/'writer',
                               STATE=root/'status', SIGNATURE=root/'sent')
        paths.start()
        self.addCleanup(paths.stop)
        initialize_database(self.db)
        with transaction(self.db) as db:
            db.executemany("""INSERT INTO books(book_number,title,author,shelf_number,available_quantity,is_active)
                VALUES(?,?,'private author','private shelf',?,?)""",
                [('111','Bilim',1,1),('222','Bilim',0,1),('333','Öykü',0,1),('444','Inactive',1,0)])

    @patch.object(c,'upload')
    def test_retry_and_changes(self,send):
        c.sync()
        send.assert_not_called()
        c.write(c.KEY,'a'*64)
        self.assertEqual(c.KEY.stat().st_mode & 0o777,0o600)
        send.side_effect=[OSError('offline'),2,2,2,0]
        c.sync()
        self.assertEqual([r[:2] for r in json.loads(send.call_args.args[1])],[['Bilim',1],['Öykü',0]])
        self.assertFalse(c.SIGNATURE.exists())
        with transaction(self.db) as db:
            db.execute("UPDATE books SET available_quantity=0 WHERE book_number='111'")
        c.sync()
        self.assertEqual([r[:2] for r in json.loads(send.call_args.args[1])],[['Bilim',0],['Öykü',0]])
        c.sync()
        self.assertEqual(send.call_count,2)
        with transaction(self.db) as db:
            db.execute("UPDATE books SET available_quantity=1 WHERE book_number='222'")
        c.sync()
        self.assertEqual(json.loads(send.call_args.args[1])[0][:2],['Bilim',1])
        with transaction(self.db) as db:
            db.execute("UPDATE books SET title='Yaz' WHERE title='Öykü'")
        c.sync()
        self.assertEqual(json.loads(send.call_args.args[1])[1][:2],['Yaz',0])
        with transaction(self.db) as db:
            db.execute("UPDATE books SET is_active=0")
        c.sync()
        self.assertEqual(json.loads(send.call_args.args[1]),[])

    @patch.object(c,'upload')
    def test_missing_db_never_erases_cloud(self,send):
        c.write(c.KEY,'a'*64)
        self.db.unlink()
        c.sync()
        send.assert_not_called()

    def test_shelves_privacy(self):
        with transaction(self.db) as db:
            db.execute("UPDATE books SET category='Bilim', author='Yazar', description='secret', shelf_number='A-1', publisher='ABC', publication_year=2020, isbn='123'")
            db.execute("UPDATE books SET shelf_number='B-2' WHERE book_number='222'")
        rows=json.loads(c.snapshot(self.db))
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0],['Bilim',1,'Yazar','Bilim','A-1','ABC',2020,'123',1])
        self.assertEqual(rows[1],['Bilim',0,'Yazar','Bilim','B-2','ABC',2020,'123',1])
        self.assertNotIn('secret',str(rows))
        self.assertNotIn('Inactive',str(rows))

    @patch.object(c,'upload')
    def test_periodic(self,send):
        c.write(c.KEY,'a'*64)
        self.assertEqual(c.minutes(),30)
        c._run()
        send.assert_not_called()
        with transaction(self.db) as db:
            db.execute("INSERT INTO settings(key,value) VALUES('ubuntu_local_v1','done')")
        send.side_effect=[OSError("offline"),2,2]
        c._run()
        self.assertFalse(c.SIGNATURE.exists())
        c._run()
        c._run()
        self.assertEqual(send.call_count,2)
        with transaction(self.db) as db:
            db.execute("UPDATE books SET available_quantity=0")
        c.set_minutes(0)
        c._run()
        self.assertEqual(send.call_count,2)
        c.set_minutes(15)
        c._run()
        self.assertEqual(send.call_count,3)
        with transaction(self.db) as db:db.execute("UPDATE books SET is_active=0")
        c._run()
        self.assertEqual(send.call_count,3)
