"""Single transactional import of the frozen, authenticated Web loan ledger."""
import json
from datetime import date,datetime
from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection,transaction
from .backups import Backups
from . import cloud_catalog as cloud

MARK='ubuntu_local_v1'
def done(c):
    return bool(c.execute("SELECT 1 FROM settings WHERE key=? AND value='done'",(MARK,)).fetchone())

def required(db=VERITABANI_YOLU):
    if not (cloud.SHARED.exists() or cloud.KEY.exists()):return False
    with database_connection(db) as c:return not done(c)

def plan(c,items):
    if done(c):raise ValueError("Geçiş daha önce tamamlandı.")
    books={}
    for b in c.execute("SELECT * FROM books WHERE is_active=1"):
        ref=tuple(b[k] if k=='publication_year' else (b[k] or '').strip(' ') for k in
                  ('title','author','category','shelf_number','publisher','publication_year','isbn'))
        books.setdefault(ref,[]).append(b)
    ids=set()
    result=[]
    used=set()
    for r in items:
        ref=tuple(json.loads(r['ref']))
        if not r['id'] or r['id'] in ids or len(ref)!=7:raise ValueError("Geçersiz veya yinelenmiş Web kaydı.")
        ids.add(r['id'])
        day=date.fromisoformat(r['date'])
        due=date.fromisoformat(r['due'])
        if due<day:raise ValueError("Web tarihlerini kontrol edin.")
        student=c.execute("SELECT id FROM students WHERE student_number=? AND is_active=1",(r['no'],)).fetchone()
        label=f"{r['no']} · {ref[0]} · Raf {ref[3]} · {day} / {due}"
        if not student:raise ValueError(label+" — Aktif öğrenci bulunamadı. Öğrenci kaydını kontrol edin.")
        matches=books.get(ref,[])
        if len(matches)!=1:raise ValueError(label+" — Künye tek bir yerel kayıtla eşleşmedi. Kitap bilgilerini kontrol edin.")
        book=matches[0]
        pair=(student[0],book['id'])
        if pair in used or c.execute("SELECT 1 FROM loans WHERE student_id=? AND book_id=? AND status='borrowed'",pair).fetchone():
            raise ValueError(label+" — Mükerrer ödünç olasılığı. Yerel ödünçleri kontrol edin.")
        used.add(pair)
        result.append((*pair,day.isoformat(),due.isoformat(),label))
    return result

def finish(user,items,expected,db=VERITABANI_YOLU):
    if not user.has_permission("settings_manage"):raise PermissionError()
    backup=Backups(db)
    target=backup.root / datetime.now().strftime("ubuntu_gecis_%Y%m%d_%H%M%S_%f.db")
    backup.save("manuel",destination=target)
    with transaction(db) as c:
        rows=plan(c,items)
        if rows!=expected:raise ValueError("Kayıtlar değişti. Yeniden kontrol edin.")
        for sid,bid,start,due,label in rows:
            if c.execute("UPDATE books SET available_quantity=available_quantity-1,updated_at=CURRENT_TIMESTAMP WHERE id=? AND available_quantity>0",(bid,)).rowcount!=1:
                raise ValueError(label+" — Kullanılabilir kopya yok.")
            c.execute("INSERT INTO loans(student_id,book_id,loan_date,due_date,status,notes) VALUES(?,?,?,?,'borrowed','Web geçişi')",(sid,bid,start,due))
        c.execute("INSERT INTO settings(key,value) VALUES(?,'done')",(MARK,))
        c.execute("INSERT INTO audit_logs(user_id,action,entity_type,details) VALUES(?,?,?,?)",(user.id,'migration','loan',json.dumps({'count':len(rows)})))
    return target
