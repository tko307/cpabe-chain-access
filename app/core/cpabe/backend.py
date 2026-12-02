from __future__ import annotations

from abc import ABC, abstractmethod

from app.config import Settings


class AccessDenied(RuntimeError):
    pass


class CPABEBackend(ABC):
    name: str

    @abstractmethod
    def setup(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def issue_keys(self, user_id: str, attributes: list[str]) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def get_user_attributes(self, user_id: str) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def encrypt(self, plaintext: str, policy: str, metadata: dict | None = None) -> dict:
        raise NotImplementedError

    @abstractmethod
    def decrypt(self, package: dict, user_id: str) -> str:
        raise NotImplementedError


def build_backend(settings: Settings) -> CPABEBackend:
    if settings.backend == "charm":
        from app.core.cpabe.charm_backend import CharmCPABEBackend

        return CharmCPABEBackend(settings)

    from app.core.cpabe.compat_backend import CompatCPABEBackend

    return CompatCPABEBackend(settings)

