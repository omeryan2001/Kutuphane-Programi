ASCII = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')
from kutuphane.database import database_connection, transaction
from .data_transfer_service import DataTransferError
from .backups import Backups

def snapshot(db):
    return {r['book_number'].translate(ASCII):dict(r) for r in db.execute('SELECT * FROM books')}

def apply_list(service, rows, errors, review):
    if errors or not rows:
        raise DataTransferError("Hiçbir kayıt değiştirilmedi.\n" + ("\n".join(errors[:12]) or "Liste boş."))
    path = service.database_path
    with database_connection(path) as db:
        before = snapshot(db)
    missing = {k:v for k,v in before.items() if v['is_active']}
    changes = []
    details = []
    labels = {'title':'Ad','author':'Yazar','category':'Tür','publisher':'Yayınevi',
              'isbn':'ISBN','publication_year':'Yıl','shelf_number':'Raf',
              'description':'Açıklama','total_quantity':'Adet'}
    counts = dict(yeni=0, güncel=0, aynı=0, yeniden=0)
    for n,data,restore in rows:
        code = data['book_number'].translate(ASCII)
        old = before.get(code)
        missing.pop(code,None)
        if (old and not old['is_active'] and old['id'] != restore) or (restore and (not old or old['is_active'])):
            raise DataTransferError("Liste değişti. Dosyayı tekrar seçin.")
        clean = service.catalog._validate_book(data)
        tag = f"{data['book_number']} · {data['title']}"
        if not old:
            clean['available_quantity'] = clean['total_quantity']
            changes.append((None,clean))
            counts['yeni'] += 1
            details.append('Yeni · '+tag)
            continue
        if restore:
            service.catalog.check_reimport(old,data)
        diff = {k:clean[k] for k in labels if k in data and str(clean[k]) != str(old[k] if old[k] is not None else '')}
        if not diff and not restore:
            counts['aynı'] += 1
            continue
        details.append(('Yeniden etkinleştir · ' if restore else 'Güncelle · ')+tag)
        for k,v in diff.items():
            details.append(f"   {labels[k]}: {old[k] or '—'} → {v}")
        used = old['total_quantity'] - old['available_quantity']
        if restore:
            diff['is_active'] = 1
            counts['yeniden'] += 1
        else:
            counts['güncel'] += 1
        if restore or 'total_quantity' in diff:
            free = diff.get('total_quantity',old['total_quantity']) - (0 if restore else used)
            if free < 0:
                raise DataTransferError(f"Satır {n}: Ödünç veya ayrılmış adet toplamı aşıyor.")
            diff['available_quantity'] = free
        changes.append((old['id'],diff))
    summary = "Yeni: {yeni} • Güncellenecek: {güncel} • Aynı: {aynı}\nYeniden etkinleşecek: {yeniden}".format(**counts)
    absent = [f"{v['book_number']} · {v['title']}" for v in missing.values()]
    choice = review(summary,details,absent)
    if choice not in ('keep','disable'):
        return None
    remove = list(missing.values()) if choice=='disable' else []
    if changes or remove:
        with transaction(path) as db:
            db.execute("BEGIN IMMEDIATE")
            if snapshot(db)!=before:
                raise DataTransferError("Katalog değişti. Dosyayı tekrar seçin.")
            Backups(path).save('kitap')
            for bid,values in changes:
                if bid is None:
                    db.execute(f"INSERT INTO books ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",tuple(values.values()))
                else:
                    if 'is_active' in values:
                        check_free(db,bid)
                    sets=','.join(k+'=?' for k in values)
                    db.execute(f"UPDATE books SET {sets},updated_at=CURRENT_TIMESTAMP WHERE id=?",(*values.values(),bid))
            for old in remove:
                check_free(db,old['id'])
                db.execute("UPDATE books SET is_active=0,updated_at=CURRENT_TIMESTAMP WHERE id=?",(old['id'],))
    return ("Yeni: {yeni} • Güncellenen: {güncel} • Aynı: {aynı}\nYeniden etkinleşen: {yeniden}".format(**counts)
            + f" • Pasife alınan: {len(remove)}")

def check_free(db,bid):
    if db.execute("""SELECT 1 FROM loans WHERE book_id=? AND status='borrowed'
        UNION ALL SELECT 1 FROM desk_holds WHERE book=? AND state='held'""",(bid,bid)).fetchone():
        raise DataTransferError("Ödünçte veya ayrılmış kitap pasife alınamaz ya da yeniden açılamaz. Tüm işlem geri alındı. Eksikleri koruyarak deneyin.")
