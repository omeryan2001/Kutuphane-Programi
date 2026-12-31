"""Oturum acan kullaniciyi temsil eden veri modeli."""

from dataclasses import dataclass


ADMIN_ROLE = "admin"
LIBRARIAN_ROLE = "librarian"

STUDENT_ROLE = "student_duty"

ROLE_LABELS = {
    STUDENT_ROLE: "Öğrenci modu",
    ADMIN_ROLE: "Yönetici",
    LIBRARIAN_ROLE: "Kütüphane Görevlisi",
}

ROLE_PERMISSIONS = {
    STUDENT_ROLE: {"book_search", "student_search", "loan_create", "loan_return",
                   "overdue_view", "catalog_edit", "category_view"},
    ADMIN_ROLE: {"*"},
    LIBRARIAN_ROLE: {
        "book_search",
        "student_search",
        "loan_create",
        "loan_return",
    },
}


@dataclass(frozen=True, slots=True)
class SessionUser:
    """Başarılı girişten sonra uygulama boyunca taşınan kullanıcı."""

    id: int | None
    username: str
    full_name: str
    role: str

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)

    def has_permission(self, permission: str) -> bool:
        permissions = ROLE_PERMISSIONS.get(self.role, set())
        return "*" in permissions or permission in permissions


STUDENT = SessionUser(None, "", "Görevli öğrenci", STUDENT_ROLE)
