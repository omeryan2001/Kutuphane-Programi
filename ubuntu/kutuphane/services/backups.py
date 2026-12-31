"""Ubuntu yerel yedekleri ve açıkça seçilen harici kopyalar."""
import fcntl
import os
import re
import sqlite3
import tempfile
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from kutuphane.config import VERITABANI_YOLU
from kutuphane.services.data_transfer_service import DataTransferError, DataTransferService

AUTO = re.compile(r"ktp_(gunluk|kapanis|kitap|ogrenci)_(\d{8})_\d{6}_\d{6}\.db")


class Backups:
    def __init__(self, database=VERITABANI_YOLU):
        self.db = Path(database)
        self.root = self.db.parent / "yedekler"
        self.folder = self.root / "otomatik"

    def _snapshot(self, dest):
        if not self.db.is_file() or not dest.parent.is_dir():
            raise DataTransferError("Veritabanı veya hedef klasör bulunamadı.")
        if dest.is_symlink() or dest.resolve() == self.db.resolve():
            raise DataTransferError("Bu hedef kullanılamaz.")
        with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".ktp-",delete=False) as f:
            tmp = Path(f.name)
        try:
            deadline = time.monotonic()+60
            def progress(*_):
                if time.monotonic()>deadline:
                    raise DataTransferError("Veritabanı kopyalama süresi aşıldı.")
            with closing(sqlite3.connect(self.db.resolve().as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(tmp)) as target:
                src.backup(target, pages=256, progress=progress)
                target.execute("PRAGMA journal_mode=DELETE").fetchone()
            DataTransferService._validate_database(tmp)
            with tmp.open("rb") as file:
                os.fsync(file.fileno())
            os.replace(tmp,dest)
            return dest
        finally:
            tmp.unlink(missing_ok=True)

    def save(self, kind, now=None, destination=None):
        now = now or datetime.now()
        try:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            with (self.folder/".lock").open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                if kind=="silme":
                    return self._snapshot(self.root / f"kitap_silme_oncesi_{now:%Y%m%d_%H%M%S_%f}.db")
                if kind in ("usb","manuel"):
                    dest=Path(destination)
                    if kind=="usb":
                        dest=dest / f"KTP_USB_{now:%Y%m%d_%H%M%S_%f}.db"
                    if self.folder.resolve() in dest.resolve().parents:
                        raise DataTransferError("Elle yedeklemek için otomatik yedek klasörü dışında bir konum seçin.")
                    result=self._snapshot(dest)
                    if kind == "usb":
                        parent = os.open(dest.parent, os.O_RDONLY | os.O_DIRECTORY)
                        try:
                            os.fsync(parent)
                        finally:
                            os.close(parent)
                        DataTransferService._validate_database(result)
                    (self.root/("."+kind)).touch()
                    return result
                if kind not in ("gunluk","kapanis","kitap","ogrenci"):
                    raise ValueError(kind)
                if kind=="gunluk":
                    for old in self.folder.glob(f"ktp_gunluk_{now:%Y%m%d}_*.db"):
                        if AUTO.fullmatch(old.name) and old.is_file() and not old.is_symlink():
                            try:
                                DataTransferService._validate_database(old)
                                return old
                            except DataTransferError:
                                pass
                dest=self.folder / f"ktp_{kind}_{now:%Y%m%d_%H%M%S_%f}.db"
                result=self._snapshot(dest)
                cutoff=(now.date()-timedelta(days=29)).strftime("%Y%m%d")
                for p in self.folder.iterdir():
                    match=AUTO.fullmatch(p.name)
                    if match and match[2]<cutoff and not p.is_symlink() and p.is_file():
                        try:
                            p.unlink()
                        except OSError:
                            pass
                return result
        except (OSError,sqlite3.Error) as exc:
            raise DataTransferError("Yedekleme tamamlanamadı. Klasör izinlerini ve boş disk alanını kontrol edin.") from exc

    def status(self):
        try:
            entries=[]
            for p in self.folder.glob("*.db"):
                m=AUTO.fullmatch(p.name)
                if m and p.is_file() and not p.is_symlink():
                    entries.append((p.stat().st_mtime,{"gunluk":"Günlük","kapanis":"Kapanış","kitap":"Kitap aktarımı öncesi","ogrenci":"Öğrenci aktarımı öncesi"}[m[1]]))
            for p in self.root.glob("*.db"):
                if p.is_file() and not p.is_symlink() and p.name.startswith(("kutuphane_yedek_","geri_yukleme_oncesi_","kitap_silme_oncesi_")):
                    entries.append((p.stat().st_mtime,"Güvenlik kopyası"))
            for name,label in [(".usb","USB"),(".manuel","Elle")]:
                p=self.root/name
                if p.exists():
                    entries.append((p.stat().st_mtime,label))
            if not entries:
                return "Henüz yedek yok"
            stamp,label=max(entries)
            return f"Son yedek  {datetime.fromtimestamp(stamp):%d.%m.%Y %H:%M:%S}  ·  {label}"
        except OSError:
            return "Yedek bilgisi okunamadı"


if __name__=="__main__" and VERITABANI_YOLU.is_file():
    Backups().save("gunluk")
