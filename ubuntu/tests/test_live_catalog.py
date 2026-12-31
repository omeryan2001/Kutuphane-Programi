import unittest,subprocess,sys,os,tempfile
class LiveCatalog(unittest.TestCase):
    def test_refresh(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable,'tests/test_live_catalog.py'],env=dict(os.environ,HOME=d,XDG_DATA_HOME=d,QT_QPA_PLATFORM="offscreen",PYTHONPATH=os.getcwd()+os.pathsep+os.getenv("PYTHONPATH","")),check=True,timeout=30)

if __name__=="__main__":
    import json,threading,time
    from datetime import date
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from PySide6.QtWidgets import QApplication
    from kutuphane.app import AuthService,initialize_database,STUDENT,CatalogService,LoanService,AnaPanel,dashboard_summary
    from kutuphane.services import cloud_catalog as cloud
    from kutuphane.database import transaction
    app=QApplication([])
    initialize_database()
    cat=CatalogService()
    day=date.today()
    sid=cat.create_student(dict(student_number="009",first_name="Sample",last_name="Student",class_level="10",branch="A",registration_date=day.isoformat()))
    bid=cat.create_book(dict(book_number="001",title="Test",author="Author",shelf_number="B-9",total_quantity=1))
    with transaction(cloud.VERITABANI_YOLU) as db:
        db.execute("INSERT INTO settings(key,value) VALUES('ubuntu_local_v1','done')")
    cloud.write(cloud.KEY,"a"*64)
    values=[]
    got=threading.Event()
    release=threading.Event()
    class H(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            data=self.rfile.read(int(self.headers['Content-Length']))
            assert b"Sample" not in data and b"009" not in data
            assert self.headers["X-Library-Client"]=="ubuntu-local-v1"
            values.append(json.loads(data))
            if len(values)==1:
                got.set()
                release.wait(3)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"saved":1}')
        def do_GET(self):
            assert "X-Library-Key" not in self.headers
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(dict(books=values[-1])).encode())
    server=ThreadingHTTPServer(("127.0.0.1",0),H)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    cloud.ENDPOINT='http://127.0.0.1:%d/'%server.server_port
    panel=AnaPanel(STUDENT,dashboard_summary())
    cloud.start()
    svc=LoanService()
    loan=svc.create_loan(sid,bid,day,day,STUDENT)
    assert got.wait(2)
    svc.return_with_location(loan,day,STUDENT)
    release.set()
    end=time.monotonic()+4
    while len(values)<2 or not cloud.SIGNATURE.exists() or "Son doğrulama" not in cloud.read(cloud.STATE):
        assert time.monotonic()<end,cloud.read(cloud.STATE)
        time.sleep(.02)
    assert [d[0][1] for d in values]==[0,1]
    panel.catalog_status()
    assert "Son doğrulama" in panel.cloud_label.text()
    cloud.set_minutes(0)
    loan=svc.create_loan(sid,bid,day,day,STUDENT)
    time.sleep(.15)
    assert len(values)==2
    server.shutdown()
