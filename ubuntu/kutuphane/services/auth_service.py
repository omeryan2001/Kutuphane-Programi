"""Parola hashleme, kullanıcı oluşturma ve giriş doğrulama servisi."""

import json
import sqlite3

from kutuphane.config import VERITABANI_YOLU
from kutuphane.database import database_connection, transaction
from kutuphane.models import ADMIN_ROLE, LIBRARIAN_ROLE, SessionUser
from kutuphane.utils import ScryptPasswordHasher


class AuthenticationError(Exception):
    """Kullanıcıya güvenle gösterilebilecek doğrulama hatası."""


class AuthService:
    """Kullanıcı hesaplarıyla ilgili iş kurallarını uygular."""

    def __init__(self, database_path=VERITABANI_YOLU) -> None:
        self.database_path = database_path
        self.password_hasher = ScryptPasswordHasher()

    def users_exist(self) -> bool:
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT EXISTS(SELECT 1 FROM users) AS result"
            ).fetchone()
        return bool(row["result"])

    def create_initial_admin(
        self,
        username: str,
        full_name: str,
        password: str,
    ) -> SessionUser:
        """Yalnızca hiç kullanıcı yokken ilk yönetici hesabını oluşturur."""
        if self.users_exist():
            raise AuthenticationError("İlk yönetici hesabı zaten oluşturulmuş.")

        return self.create_user(
            username=username,
            full_name=full_name,
            password=password,
            role=ADMIN_ROLE,
            acting_user=None,
        )

    def create_user(
        self,
        username: str,
        full_name: str,
        password: str,
        role: str,
        acting_user: SessionUser | None,
    ) -> SessionUser:
        username = self._validate_username(username)
        full_name = self._validate_full_name(full_name)
        self._validate_password(password)

        if role not in {ADMIN_ROLE, LIBRARIAN_ROLE}:
            raise AuthenticationError("Geçersiz kullanıcı rolü.")

        if acting_user is not None and acting_user.role != ADMIN_ROLE:
            raise AuthenticationError("Kullanıcı oluşturma yetkiniz yok.")

        password_hash = self.password_hasher.hash(password)

        try:
            with transaction(self.database_path) as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO users (
                        username, password_hash, full_name, role
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (username, password_hash, full_name, role),
                )
                user_id = int(cursor.lastrowid)
                connection.execute(
                    """
                    INSERT INTO audit_logs (
                        user_id, action, entity_type, entity_id, details
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        acting_user.id if acting_user else user_id,
                        "create",
                        "user",
                        user_id,
                        json.dumps(
                            {"username": username, "role": role},
                            ensure_ascii=False,
                        ),
                    ),
                )
        except sqlite3.IntegrityError as error:
            if "users.username" in str(error):
                raise AuthenticationError(
                    "Bu kullanıcı adı daha önce kullanılmış."
                ) from error
            raise AuthenticationError("Kullanıcı kaydedilemedi.") from error

        return SessionUser(user_id, username, full_name, role)

    def authenticate(self, username: str, password: str) -> SessionUser | None:
        """Bilgiler doğruysa oturum kullanıcısını, değilse None döndürür."""
        normalized_username = username.strip()
        if not normalized_username or not password:
            return None

        with database_connection(self.database_path) as connection:
            row = connection.execute(
                """
                SELECT id, username, password_hash, full_name, role, is_active
                FROM users
                WHERE username = ? COLLATE NOCASE
                """,
                (normalized_username,),
            ).fetchone()

        if row is None or not bool(row["is_active"]):
            return None

        if not self.password_hasher.verify(row["password_hash"], password):
            return None

        with transaction(self.database_path) as connection:
            if self.password_hasher.check_needs_rehash(row["password_hash"]):
                connection.execute(
                    """
                    UPDATE users
                    SET password_hash = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (self.password_hasher.hash(password), row["id"]),
                )

            connection.execute(
                "UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE id = ?",
                (row["id"],),
            )
            connection.execute(
                """
                INSERT INTO audit_logs (
                    user_id, action, entity_type, entity_id, details
                ) VALUES (?, 'login', 'user', ?, ?)
                """,
                (row["id"], row["id"], "Başarılı kullanıcı girişi"),
            )

        return SessionUser(
            id=int(row["id"]),
            username=row["username"],
            full_name=row["full_name"],
            role=row["role"],
        )

    def list_users(self) -> list[dict]:
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT id, username, full_name, role, is_active,
                       last_login_at, created_at
                FROM users
                ORDER BY full_name COLLATE NOCASE
                """
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _validate_username(username: str) -> str:
        normalized = username.strip()
        if len(normalized) < 3 or len(normalized) > 50:
            raise AuthenticationError(
                "Kullanıcı adı 3 ile 50 karakter arasında olmalıdır."
            )
        if any(character.isspace() for character in normalized):
            raise AuthenticationError("Kullanıcı adında boşluk bulunamaz.")
        return normalized

    @staticmethod
    def _validate_full_name(full_name: str) -> str:
        normalized = " ".join(full_name.split())
        if len(normalized) < 3 or len(normalized) > 120:
            raise AuthenticationError("Ad soyad bilgisi geçerli değil.")
        return normalized

    @staticmethod
    def _validate_password(password: str) -> None:
        if len(password) < 8:
            raise AuthenticationError("Parola en az 8 karakter olmalıdır.")
        if not any(character.isupper() for character in password):
            raise AuthenticationError("Parolada en az bir büyük harf olmalıdır.")
        if not any(character.islower() for character in password):
            raise AuthenticationError("Parolada en az bir küçük harf olmalıdır.")
        if not any(character.isdigit() for character in password):
            raise AuthenticationError("Parolada en az bir rakam olmalıdır.")
