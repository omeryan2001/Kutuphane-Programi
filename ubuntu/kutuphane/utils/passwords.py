"""Standart kutuphane ile guvenli scrypt parola hashleme."""

import base64
import hashlib
import hmac
import secrets


class PasswordHashError(ValueError):
    """Kayitli parola hash bicimi gecersiz oldugunda olusur."""


class ScryptPasswordHasher:
    """Her parola icin rastgele salt kullanan scrypt hasher."""

    ALGORITHM = "scrypt"
    N = 2**14
    R = 8
    P = 1
    SALT_BYTES = 16
    KEY_BYTES = 32

    def hash(self, password: str) -> str:
        salt = secrets.token_bytes(self.SALT_BYTES)
        derived_key = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=self.N,
            r=self.R,
            p=self.P,
            dklen=self.KEY_BYTES,
        )
        salt_text = base64.urlsafe_b64encode(salt).decode("ascii")
        key_text = base64.urlsafe_b64encode(derived_key).decode("ascii")
        return f"${self.ALGORITHM}${self.N}${self.R}${self.P}${salt_text}${key_text}"

    def verify(self, stored_hash: str, password: str) -> bool:
        try:
            algorithm, n, r, p, salt_text, key_text = self._parse(stored_hash)
            if algorithm != self.ALGORITHM:
                return False

            salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
            expected_key = base64.urlsafe_b64decode(key_text.encode("ascii"))
            actual_key = hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt,
                n=n,
                r=r,
                p=p,
                dklen=len(expected_key),
            )
            return hmac.compare_digest(actual_key, expected_key)
        except (ValueError, TypeError, PasswordHashError):
            return False

    def check_needs_rehash(self, stored_hash: str) -> bool:
        try:
            algorithm, n, r, p, _, _ = self._parse(stored_hash)
        except PasswordHashError:
            return True
        return (
            algorithm != self.ALGORITHM
            or n != self.N
            or r != self.R
            or p != self.P
        )

    @staticmethod
    def _parse(stored_hash: str) -> tuple[str, int, int, int, str, str]:
        parts = stored_hash.split("$")
        if len(parts) != 7 or parts[0] != "":
            raise PasswordHashError("Gecersiz parola hash bicimi.")
        try:
            return (
                parts[1],
                int(parts[2]),
                int(parts[3]),
                int(parts[4]),
                parts[5],
                parts[6],
            )
        except (TypeError, ValueError) as error:
            raise PasswordHashError("Gecersiz parola hash parametresi.") from error
