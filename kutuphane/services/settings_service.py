"""Program ayarlarini okuma ve guncelleme servisi."""

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection, transaction


class SettingsError(Exception):
    pass


class SettingsService:
    def __init__(self, database_path=VERITABANI_YOLU) -> None:
        self.database_path = database_path

    def get_int(self, key: str, default: int) -> int:
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        try:
            return int(row["value"]) if row else default
        except (TypeError, ValueError):
            return default

    def update_loan_settings(self, default_days: int, max_loans: int) -> None:
        if not 1 <= default_days <= 365:
            raise SettingsError("Varsayilan odunc suresi 1-365 gun arasinda olmalidir.")
        if not 1 <= max_loans <= 20:
            raise SettingsError("En fazla aktif kitap sayisi 1-20 arasinda olmalidir.")

        with transaction(self.database_path) as connection:
            connection.execute(
                """
                UPDATE settings SET value = ?, updated_at = CURRENT_TIMESTAMP
                WHERE key = 'default_loan_days'
                """,
                (str(default_days),),
            )
            connection.execute(
                """
                UPDATE settings SET value = ?, updated_at = CURRENT_TIMESTAMP
                WHERE key = 'max_active_loans'
                """,
                (str(max_loans),),
            )
