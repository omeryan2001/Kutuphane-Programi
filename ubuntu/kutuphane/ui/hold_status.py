"""Run reservation maintenance outside Qt's GUI thread. At most one pending job."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from PySide6.QtCore import QObject,QTimer,Signal

_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="ktp-reservation-count")

def snapshot(previous):
    from kutuphane.services import desk
    from kutuphane.database import transaction,dashboard_summary
    with transaction() as db:
        db.execute('PRAGMA busy_timeout=80')
        expired=desk.expire(db,desk.now())
        count=db.execute("SELECT count(*) FROM desk_holds WHERE state='held'").fetchone()[0]
    if expired:desk.cloud.changed()
    return count,dashboard_summary()

class HoldStatus(QObject):
    updated=Signal(int,object)
    def __init__(self,parent):
        super().__init__(parent)
        self.count=None
        self.summary=None
        self.future=None
        self.dirty=False
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.collect)
        self.timer.setInterval(80)
    def request(self,invalidate=False):
        if invalidate:
            self.dirty=True
            self.summary=None
        if self.future is not None:return
        self.dirty=False
        self.future=_pool.submit(snapshot,self.count)
        self.timer.start()
    def collect(self):
        if self.future is None or not self.future.done():return
        self.timer.stop()
        result=self.future
        self.future=None
        if self.dirty:
            self.request()
            return
        try:
            count,summary=result.result()
        except (sqlite3.Error,OSError):
            return
        if count!=self.count or self.summary!=summary:
            self.count=count
            self.summary=summary
            self.updated.emit(count,summary)
