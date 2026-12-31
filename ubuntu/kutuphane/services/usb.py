"""Yalnızca bağlanmış USB veri bölümlerini göster."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess

from .backups import Backups, DataTransferError


@dataclass(frozen=True)
class Drive:
    path: Path
    label: str
    identity: tuple
    total: int
    free: int
    readonly: bool


def partitions(nodes, usb=False):
    for node in nodes:
        connected = usb or node.get("tran") == "usb"
        if connected and str(node.get("label") or "").upper() not in ("EFI", "EFI SYSTEM PARTITION"):
            for mount in node.get("mountpoints") or []:
                if mount and mount.startswith(("/media/", "/run/media/", "/mnt/")):
                    yield node, Path(mount)
        yield from partitions(node.get("children", []), connected)


def scan():
    try:
        data = subprocess.check_output(
            ["/usr/bin/lsblk", "--json", "--tree", "--output",
             "NAME,TRAN,LABEL,MOUNTPOINTS,RO,UUID"], timeout=5, stderr=subprocess.DEVNULL)
        nodes = json.loads(data)["blockdevices"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        raise DataTransferError("USB listesi okunamadı. Dosyalar’dan belleği açıp tekrar deneyin.") from exc
    found = {}
    for node, path in partitions(nodes):
        try:
            if path.resolve() != path or not path.is_mount():
                continue
            stats = path.stat()
            usage = shutil.disk_usage(path)
            ro = (str(node.get("ro")).lower() in ("true","1") or
                  bool(os.statvfs(path).f_flag & os.ST_RDONLY) or not os.access(path, os.W_OK))
            identity = (node["name"], node.get("uuid"), stats.st_dev, stats.st_ino)
            found[path] = Drive(path, node.get("label") or path.name, identity,
                                usage.total, usage.free, ro)
        except OSError:
            continue
    return list(found.values())


def write_verified(drive, backups=None):
    service = backups or Backups()
    def check():
        for current in scan():
            if drive.identity == current.identity and drive.path == current.path:
                return current
        raise DataTransferError("Bellek çıkarıldı veya değişti. Yenileyip hedefi tekrar seçin.")
    target = check()
    if target.readonly:
        raise DataTransferError("Bu belleğe yazılamıyor. Yazma iznini kontrol edin.")
    if target.free < service.db.stat().st_size + 65536:
        raise DataTransferError("USB bellekte yeterli boş alan yok.")
    # Keep the chosen filesystem open for the entire SQLite copy.
    fd = os.open(target.path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if os.fstat(fd).st_dev != target.identity[2]:
            raise DataTransferError("Hedef değişti. USB listesini yenileyin.")
        saved = service.save("usb", destination=Path("/proc/self/fd") / str(fd))
        check()
        return target.path / saved.name
    finally:
        os.close(fd)


def restore_from_usb(drive, path, transfer):
    """Önce seçilen USB kopyasını yerel olarak hazırla, sonra güvenli geri yükle."""
    import tempfile
    import stat
    source = Path(path)
    try:
        if not any(d.path == drive.path and d.identity == drive.identity for d in scan()):
            raise DataTransferError("USB bellek değişti veya çıkarıldı. Yeniden seçin.")
        if (source.suffix.lower() != ".db" or not source.is_relative_to(drive.path)
                or source.resolve(strict=True) != source or not source.is_file()):
            raise DataTransferError("Seçilen USB bellekteki bir .db yedeğini seçin.")
        with tempfile.TemporaryDirectory(dir=transfer.database_path.parent) as folder:
            staged = Path(folder) / "yedek.db"
            with source.open("rb") as stream:
                meta = os.fstat(stream.fileno())
                if not stat.S_ISREG(meta.st_mode) or meta.st_dev != drive.identity[2]:
                    raise DataTransferError("Dosya seçilen USB bellekte bulunamadı.")
                with staged.open("xb") as out:
                    shutil.copyfileobj(stream, out)
                if staged.stat().st_size != meta.st_size:
                    raise DataTransferError("USB yedeği eksik okundu.")
            # restore_database validates the local snapshot before making any changes.
            return transfer.restore_database(staged)
    except (OSError, RuntimeError) as exc:
        raise DataTransferError("USB yedeği okunamadı. Bağlantıyı ve boş disk alanını kontrol edin.") from exc
