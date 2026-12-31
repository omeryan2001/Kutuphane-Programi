import os,sys,unittest,subprocess,tempfile
class Local(unittest.TestCase):
    def test_local(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable,'tests/test_ubuntu_local.py'],env=dict(os.environ,HOME=d,XDG_DATA_HOME=d,QT_QPA_PLATFORM="offscreen",PYTHONPATH=os.getcwd()+os.pathsep+os.getenv("PYTHONPATH","")),check=True,timeout=30)

if __name__=="__main__":
    import json
    from datetime import date
    from unittest.mock import patch
    from PySide6.QtWidgets import QApplication,QMessageBox
    from PySide6.QtNetwork import QNetworkAccessManager
    from kutuphane.app import AuthService,CatalogService,STUDENT,LoanService,initialize_database,AnaPanel,dashboard_summary,MENU_ITEMS
    from kutuphane.services import cloud_catalog as cloud,local_transition as transition
    from kutuphane.database import database_connection
    from kutuphane.ui.odunc_pencereleri import IadePenceresi
    from kutuphane.ui.webpanel import WebPanel
    app=QApplication([])
    initialize_database()
    user=AuthService().create_initial_admin("testadmin","Test Admin","TestOnly!123")
    cat=CatalogService()
    day=date.today()
    sid=cat.create_student(dict(student_number="009",first_name="Test",last_name="Student",class_level="10",branch="A",registration_date=day.isoformat()))
    bid=cat.create_book(dict(book_number="001",title="Test",author="Author",shelf_number="B-9",total_quantity=1))
    cloud.write(cloud.SHARED,"1")
    cloud.write(cloud.KEY,"a"*64)
    row=json.loads(cloud.snapshot(cloud.VERITABANI_YOLU))[0]
    loan=dict(id="abc",no="009",ref=json.dumps([row[0]]+row[2:8]),date=day.isoformat(),due=day.isoformat())
    assert transition.required()
    with database_connection() as c:
        rows=transition.plan(c,[loan])
        try:transition.plan(c,[dict(loan,no="unknown")])
        except ValueError:pass
        else:raise AssertionError()
    with patch.object(QNetworkAccessManager,"post",side_effect=AssertionError):
        panel=AnaPanel(STUDENT,dashboard_summary())
        assert "reserve" not in [m.key for m in MENU_ITEMS]
        dlg=WebPanel(user)
        dlg.show()
        app.processEvents()
        with patch.object(QMessageBox,'exec',return_value=QMessageBox.Yes):
            dlg.commit([loan],1)
        assert not transition.required(),dlg.message.text()
        assert list((cloud.ROOT.parent/'yedekler').glob('ubuntu_gecis_*.db'))
        service=LoanService()
        d=IadePenceresi(STUDENT,service)
        assert d.table.rowCount()==1 and d.table.item(0,5).text()=="B-9"
        d.table.selectRow(0)
        with patch.object(QMessageBox,'information') as m:
            d.return_button.click()
            assert m.called
        assert d.table.rowCount()==0 and dashboard_summary()['active_loans']==0
        lid=service.create_loan(sid,bid,day,day,STUDENT)
        assert dashboard_summary()['active_loans']==1
        service.return_with_location(lid,day,STUDENT)
        assert dashboard_summary()['active_loans']==0
        with database_connection() as c:
            try:transition.plan(c,[loan])
            except ValueError:pass
            else:raise AssertionError()
        dlg.close();panel.close()
