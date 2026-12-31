from kutuphane import brand
"""Publish a snapshot containing public bibliographic and shelf data only."""
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import threading
import time
import urllib.request
from urllib.error import HTTPError
from contextlib import closing
from datetime import datetime
from pathlib import Path
from kutuphane.config import VERITABANI_YOLU

ENDPOINT = brand.SITE + "/api/kutuphane" if brand.SITE else ""
ROOT = VERITABANI_YOLU.parent / "webpanel"
KEY = ROOT / "writer"
STATE = ROOT / "status"
SIGNATURE = ROOT / "sent"


def write(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf8", delete=False) as tmp:
        tmp.write(value)
    os.replace(tmp.name, path)


def read(path):
    try:
        return path.read_text(encoding="utf8").strip()
    except FileNotFoundError:
        return ""


def snapshot(database):
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro", uri=True, timeout=2)) as db:
        # Keep each edition and shelf distinct. Never include readers, notes or transactions.
        rows = db.execute("""
            SELECT trim(title), sum(available_quantity), trim(author),
                   trim(coalesce(category,'')), trim(coalesce(shelf_number,'')),
                   trim(coalesce(publisher,'')), publication_year,
                   trim(coalesce(isbn,'')), sum(total_quantity)
            FROM books WHERE is_active=1 AND trim(title)<>''
            GROUP BY 1,3,4,5,6,7,8 ORDER BY 1,3,4,5,6,7,8
        """).fetchall()
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf8")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def upload(token, data):
    req = urllib.request.Request(ENDPOINT, data=data, headers={
        "Content-Type":"application/json", "X-Library-Key":token, "X-Library-Client":"ubuntu-local-v1", "User-Agent":"KTP-Catalog/1.8-6"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=18) as response:
        result = json.loads(response.read(2048))
        if response.status != 200 or result.get("saved") != len(json.loads(data)):
            raise ValueError("Kayıt doğrulanamadı")
        count=result["saved"]
    # Read back only the public catalogue. Never send the writer key on GET.
    check=urllib.request.Request(ENDPOINT,headers={"Cache-Control":"no-cache","User-Agent":"KTP-Catalog/1.8-6"})
    with urllib.request.build_opener(NoRedirect()).open(check,timeout=18) as response:
        rows=json.loads(response.read(8100000)).get("books")
        if response.status!=200 or rows!=json.loads(data):
            raise ValueError("Yayımlanan liste farklı")
    return count


def sync(automatic=False):
    if not KEY.exists():
        return
    with (ROOT / "sync.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "retry"
        token = read(KEY)
        if not re.fullmatch("[a-f0-9]{64}", token):
            return
        try:
            if automatic:
                from .local_transition import required
                if not minutes() or required(VERITABANI_YOLU):
                    return
            from . import desk
            if desk.MODE.is_file():return desk.sync(token)
            data = snapshot(VERITABANI_YOLU)
            if automatic and data==b"[]":
                write(STATE,"Katalog boş. İnternetteki liste korunuyor.")
                return
            signature = hashlib.sha256(b"verified-v1:"+token.encode()+data).hexdigest()
            if signature == read(SIGNATURE):
                return
            if token != read(KEY) or (automatic and not minutes()):
                return
            # An interrupted response may have reached the server. Retry even
            # if the local catalogue subsequently reverts to its old state.
            SIGNATURE.unlink(missing_ok=True)
            write(STATE,"Gönderiliyor · Katalog doğrulanacak…")
            count = upload(token, data)
            if read(KEY) != token:
                return
            write(SIGNATURE, signature)
            message = f"Son doğrulama {datetime.now():%d.%m.%Y %H:%M:%S} · {count} katalog kaydı"
            return_status=None
        except HTTPError as error:
            return_status="retry" if error.code in (408,409,429,500,502,503,504) else None
            if error.code in (401,403):
                message = "Yetki doğrulanamadı. Web bağlantı anahtarını kontrol edin."
            elif error.code in (400,413):
                message = "Kitap listesi biçim veya boyut sınırını aştı."
            else:
                message = f"Yayın doğrulanamadı · HTTP {error.code}"
        except (OSError, ValueError, sqlite3.Error, AttributeError, KeyError, TypeError, IndexError):
            return_status="retry"
            message = "Yayın doğrulanamadı. İnternet bağlantısını kontrol edin."
        if read(KEY) == token and message != read(STATE):
            write(STATE, message)
        return return_status


SHARED = ROOT / "shared"
INTERVALS = (0,5,15,30,60,120)
_timer = None

def minutes():
    try:
        n=int(read(ROOT / "publish_minutes") or "30")
        return n if n in INTERVALS else 0
    except (ValueError,OSError):
        return 0

def set_minutes(n):
    if n not in INTERVALS:raise ValueError(n)
    write(ROOT / "publish_minutes",str(n))
    if _timer is not None:
        _timer.stop()
        if n:
            _timer.start(n*60000)
            changed()


# A single background worker handles checks in order. Changes during an upload
# request another snapshot after that upload finishes.
_pending=threading.Event()
_manual=threading.Event()
def _run():
    try:
        return sync(automatic=True)
    except (OSError,sqlite3.Error):
        return "retry"

def changed():
    if _timer is not None and minutes() and KEY.is_file():
        _pending.set()

def publish_now():
    _manual.set()
    _pending.set()

def _worker():
    retry=0
    while True:
        _pending.wait()
        _pending.clear()
        manual=_manual.is_set()
        try:
            if manual:
                _manual.clear()
                SIGNATURE.unlink(missing_ok=True)
                result=sync()
            else:
                result=_run()
        except (OSError,sqlite3.Error):
            result="retry"
        if result=="retry" and minutes() and retry<3:
            delay=(10,30,90)[retry]
            retry+=1
            if not _pending.wait(delay):_pending.set()
        else:
            retry=0

def start():
    from PySide6.QtCore import QTimer,QCoreApplication
    global _timer
    if _timer is not None:return
    from . import desk
    def poll():
        if desk.MODE.exists():changed()
    global _poll
    _poll=QTimer(QCoreApplication.instance())
    _poll.timeout.connect(poll)
    _poll.start(30000)
    _timer=QTimer(QCoreApplication.instance())
    _timer.timeout.connect(changed)
    threading.Thread(target=_worker,daemon=True).start()
    n=minutes()
    if n:
        _timer.start(n*60000)
        QTimer.singleShot(1500,changed)
