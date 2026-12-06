from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class Actor:
    """Utilisateur qui agit (identifiant + rôle), transmis par l'interface aux use cases."""

    id: UUID
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_staff(self) -> bool:
        return self.role in ("mentor", "admin")

    @property
    def is_student(self) -> bool:
        return self.role == "student"
