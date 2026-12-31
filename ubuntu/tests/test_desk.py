import unittest,tempfile,os,subprocess,sys

class TestDesk(unittest.TestCase):
    def test_local_reservations(self):
        with tempfile.TemporaryDirectory() as home:
            subprocess.run([sys.executable,'-B','-c',"import runpy;runpy.run_path('tests/test_desk.py')['run']()"],
                env=dict(os.environ,HOME=home,XDG_DATA_HOME=home,QT_QPA_PLATFORM="offscreen"),check=True,timeout=35)

def run():
    from kutuphane.app import CatalogService, STUDENT, initialize_database,dashboard_summary
    from kutuphane.services import desk
    from kutuphane.services.loan_service import LoanService, LoanError
    from kutuphane.database import transaction
    from concurrent.futures import ThreadPoolExecutor
    from datetime import date
    import json
    initialize_database()
    cat=CatalogService()
    svc=LoanService()
    day=date.today()
    for i in range(1,3):
        cat.create_student(dict(student_number=str(i),first_name='Demo',last_name='Test',class_level='10',branch='A',registration_date=day.isoformat()))
        cat.create_book(dict(book_number=str(i),title='Book'+str(i),author='Writer',shelf_number='A-1',total_quantity=2 if i==2 else 1))
    desk.cloud.write(desk.MODE,'on')
    def req(i,n='1',b=1):
        return dict(id=str(i),ref=json.dumps(['Book'+str(b),'Writer','','A-1','',None,'']),no=n)
    def status(i):
        with transaction() as db:return db.execute('SELECT state FROM desk_holds WHERE id=?',(str(i),)).fetchone()[0]
    def loan(s,b=1,h=None):return svc.create_loan(s,b,day,day,STUDENT,hold_id=h)
    assert desk.deadline('2026-12-25 16:30')=='2026-12-28 17:00'
    assert desk.deadline('2026-12-31 16:30')=='2027-01-04 17:00'
    desk.process([req(-1,'99')])
    assert status(-1)=='denied'
    for i in range(100):
        batch=[req(i*2),req(i*2+1,'2')]
        with ThreadPoolExecutor(2) as pool:list(pool.map(desk.process,[batch,batch]))
        assert status(i*2)=='held' and status(i*2+1)=='denied' and len(desk.active())==1
        assert desk.cancel(str(i*2))
    desk.process([req(301)])
    try:loan(2)
    except LoanError:pass
    else:raise AssertionError()
    i=loan(1,1,'301')
    assert dashboard_summary()['active_loans']==1 and status(301)=='delivered'
    svc.return_with_location(i,day,STUDENT)
    assert dashboard_summary()['available_books']==3
    i=loan(1,2)
    desk.process([req(302,b=2)])
    assert status(302)=='denied'
    with transaction() as db:db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('max_active_loans','1')")
    desk.process([req(303)])
    assert status(303)=='denied'
    svc.return_with_location(i,day,STUDENT)
    desk.process([req(304),req(305,b=2)])
    assert status(304)=='held' and status(305)=='denied'
    with transaction() as db:desk.expire(db,'2100-01-01 00:00')
    assert status(304)=='expired' and dashboard_summary()['available_books']==3
