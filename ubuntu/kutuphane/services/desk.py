"""Single Ubuntu desk. No network calls inside a local transaction."""
from datetime import datetime, timedelta, timezone
import json, hashlib, re, urllib.request
from kutuphane.database import transaction,database_connection
from . import cloud_catalog as cloud
MODE=cloud.ROOT/'desk-mode'
ZONE=timezone(timedelta(hours=3))
def now():
    return datetime.now(ZONE).strftime('%Y-%m-%d %H:%M')
def deadline(t):
    dt=datetime.fromisoformat(t).replace(hour=17,minute=0,second=0)
    while True:
        dt+=timedelta(days=1)
        if dt.weekday()>=5 or dt.strftime('%m-%d') in ('01-01','04-23','05-01','05-19','07-15','08-30','10-28','10-29'):continue
        if any(0<=(dt-datetime.fromisoformat(start)).days<n for start,n in [
            ('2026-03-19',4),('2026-05-26',5),('2027-03-08',4),('2027-05-15',5),('2028-02-26',4),('2028-05-04',5)]):continue
        return dt.strftime('%Y-%m-%d %H:%M')
def release(db,row,status,t):
    if db.execute("UPDATE desk_holds SET state=?,updated=? WHERE id=? AND state='held'",(status,t,row['id'])).rowcount:
        db.execute('UPDATE books SET available_quantity=min(total_quantity,available_quantity+1) WHERE id=?',(row['book'],))
def expire(db,t,all_rows=False):
    rows=db.execute("SELECT * FROM desk_holds WHERE state='held' AND (? OR until_at<=?)",(all_rows,t)).fetchall()
    for r in rows:release(db,r,'cancelled' if all_rows else 'expired',t)
    return len(rows)
def balance(db,bid):
    row=db.execute("""SELECT total_quantity,
          (SELECT count(*) FROM desk_holds WHERE book=books.id AND state='held'),
          (SELECT count(*) FROM loans WHERE book_id=books.id AND status='borrowed')
          FROM books WHERE id=?""",(bid,)).fetchone()
    total,reserved,borrowed=row
    return max(0,total-reserved-borrowed),reserved,borrowed

def cancel(uid):
    with transaction() as db:
        db.execute('BEGIN IMMEDIATE')
        r=db.execute("SELECT * FROM desk_holds WHERE id=? AND state='held'",(uid,)).fetchone()
        if not r:return False
        release(db,r,'cancelled',now())
        free,held,borrowed=balance(db,r['book'])
        db.execute('UPDATE books SET available_quantity=? WHERE id=?',(free,r['book']))
    cloud.changed()
    return True
def active():
    with database_connection() as db:
        return [dict(r) for r in db.execute("""SELECT h.*,b.title,b.shelf_number,b.book_number,s.student_number,s.first_name,s.last_name
          FROM desk_holds h JOIN books b ON b.id=h.book JOIN students s ON s.id=h.student
          WHERE h.state='held' ORDER BY h.until_at,h.rowid""")]
def process(requests,t=None):
    t=t or now()
    with transaction() as db:
        db.execute('BEGIN IMMEDIATE')
        expire(db,t)
        if cloud.read(MODE)!='on':return
        limit=db.execute("SELECT value FROM settings WHERE key='max_active_loans'").fetchone()
        for item in requests:
            uid=item['id']
            if db.execute('SELECT 1 FROM desk_holds WHERE id=?',(uid,)).fetchone():continue
            ref=json.loads(item['ref'])
            sid=db.execute("SELECT id FROM students WHERE student_number=? AND is_active=1",(item['no'],)).fetchone()
            sid=sid[0] if sid else None
            bid=None
            if sid and not db.execute("SELECT 1 FROM desk_holds WHERE student=? AND state='held'",(sid,)).fetchone():
                loans={r[0] for r in db.execute("SELECT book_id FROM loans WHERE student_id=? AND status='borrowed'",(sid,))}
                ids=[r[0] for r in db.execute("""SELECT id FROM books WHERE is_active=1 AND trim(title)=? AND trim(author)=?
                 AND trim(coalesce(category,''))=? AND trim(coalesce(shelf_number,''))=? AND trim(coalesce(publisher,''))=?
                 AND publication_year IS ? AND trim(coalesce(isbn,''))=? ORDER BY available_quantity DESC,id""",ref)]
                if ids and not loans.intersection(ids) and len(loans)<(int(limit[0]) if limit else 3):
                    if db.execute("UPDATE books SET available_quantity=available_quantity-1 WHERE id=? AND available_quantity>0",(ids[0],)).rowcount:bid=ids[0]
            db.execute("INSERT INTO desk_holds VALUES(?,?,?,?,?,?)",(uid,sid,bid,'held' if bid else 'denied',deadline(t),t))
def payload(enabled,requests):
    with transaction() as db:
        db.execute('BEGIN')
        books=[];counts=[]
        for row in db.execute("""SELECT trim(title),sum(max(0,total_quantity-
          (SELECT count(*) FROM loans WHERE book_id=books.id AND status='borrowed')-
          (SELECT count(*) FROM desk_holds WHERE book=books.id AND state='held'))),trim(author),trim(coalesce(category,'')),
          trim(coalesce(shelf_number,'')),trim(coalesce(publisher,'')),publication_year,trim(coalesce(isbn,'')),
          sum(total_quantity),sum((SELECT count(*) FROM desk_holds WHERE book=books.id AND state='held'))
          FROM books WHERE is_active=1 AND trim(title)<>'' GROUP BY 1,3,4,5,6,7,8 ORDER BY 1,3,4,5,6,7,8"""):
            books.append(list(row)[:9]);counts.append(row[9])
        numbers=[r[0] for r in db.execute("SELECT student_number FROM students WHERE is_active=1 ORDER BY student_number") if re.fullmatch('[0-9]{1,12}',r[0])] if enabled else []
        answers=[dict(r) for r in db.execute("""SELECT id,state,until_at AS until FROM desk_holds WHERE state='held'
          OR updated>=datetime('now','-8 days') ORDER BY id""")]
        known={r['id'] for r in answers}
        for x in requests:
            if x['id'] not in known:
                r=db.execute('SELECT id,state,until_at AS until FROM desk_holds WHERE id=?',(x['id'],)).fetchone()
                if r:answers.append(dict(r))
    return dict(active=enabled,books=books,counts=counts,numbers=numbers,answers=answers)
def post(token,action,data):
    req=urllib.request.Request(cloud.ENDPOINT,data=json.dumps(data,ensure_ascii=False).encode(),headers={
        'Content-Type':'application/json','X-Library-Client':'ubuntu-local-v1','X-Library-Key':token,'X-Library-Action':action})
    with urllib.request.build_opener(cloud.NoRedirect()).open(req,timeout=15) as r:
        return json.loads(r.read(8000000))
def sync(token):
    mode=cloud.read(MODE)
    info=post(token,'desk_read',{})
    if cloud.read(MODE)!=mode:return
    enabled=mode=='on'
    if enabled:process(info['requests'])
    else:
        with transaction() as db:expire(db,now(),True)
    data=payload(enabled,info['requests'])
    if enabled and not data['books']:
        cloud.write(cloud.STATE,'Katalog boş. Rezervasyon yayını bekliyor.');return
    stamp=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    if stamp!=info['stamp'] or info['requests'] or info['active']!=enabled:
        if cloud.read(MODE)!=mode or cloud.read(cloud.KEY)!=token:return
        result=post(token,'desk_write',dict(data,rev=info['rev'],stamp=stamp))
        if result.get('saved')!=len(data['books']):raise ValueError()
        check=urllib.request.Request(cloud.ENDPOINT,headers={'Cache-Control':'no-cache'})
        with urllib.request.build_opener(cloud.NoRedirect()).open(check,timeout=15) as r:
            live=json.loads(r.read(8100000))
        if (data['books'] and live.get('books')!=data['books']) or live.get('held')!=(data['counts'] if enabled else []) or live.get('enabled')!=enabled:raise ValueError()
    if mode!=cloud.read(MODE):return
    if not enabled:
        MODE.unlink(missing_ok=True)
        cloud.SIGNATURE.unlink(missing_ok=True)
    cloud.write(cloud.STATE,('Rezervasyon açık' if enabled else 'Rezervasyon kapalı')+' · Son kontrol '+datetime.now(ZONE).strftime('%H:%M:%S'))
    if len(info['requests'])>=100:cloud.changed()
