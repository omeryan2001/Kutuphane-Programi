from test_excel_books import ExcelBooks as Base
from kutuphane.services.data_transfer_service import DataTransferError
from datetime import date
import unittest
class Update(unittest.TestCase):
    setUp=Base.setUp
    run_import=Base.run_import
    def apply(self,mode='keep'):
        self.w.save(self.path)
        return self.d.import_books(self.path,review=lambda *args:mode)
    def test_update(self):
        from kutuphane.app import STUDENT
        self.run_import()
        cat=self.d.catalog
        bid=cat.list_books()[0]['id']
        day=date.today()
        sid=cat.create_student(dict(student_number='123',first_name='Demo',last_name='Test',class_level='10',branch='A',registration_date=day.isoformat()))
        lid=self.d.loans.create_loan(sid,bid,day,day,STUDENT)
        self.s['D2']='Raf'
        self.s['D3']='A3'
        self.s.append([])
        self.s.append(['Yazar','Yeni',51])
        self.assertIsNone(self.apply(None))
        self.assertEqual(len(cat.list_books()),1)
        print(self.apply())
        self.assertEqual(cat.get_book(bid)['available_quantity'],0)
        self.assertEqual(cat.get_book(bid)['shelf_number'],'A3')
        self.assertTrue(list(self.path.parent.glob('yedekler/otomatik/*kitap*.db')))
        self.s['D3']=None
        self.assertIn('Aynı: 2',self.apply())
        self.s.delete_rows(3)
        self.s.append(['Yeni','Ek',99])
        with self.assertRaises(DataTransferError): self.apply('disable')
        self.assertEqual(len(cat.list_books()),2)
        self.apply()
        self.assertEqual(len(cat.list_books()),3)
        self.d.loans.return_loan(lid,day,STUDENT)
        self.apply('disable')
        self.assertEqual(len(cat.list_books()),2)
        self.s.append(['Yazar','Tekrar',51])
        with self.assertRaises(DataTransferError): self.apply()
