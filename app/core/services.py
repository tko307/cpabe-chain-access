from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.config import Settings
from app.core.chain import HashChain, canonical_hash
from app.core.cpabe import AccessDenied, CPABEBackend, build_backend


class CipherStore:
    def __init__(self, path: Path):
        self.path = path
        self._values: dict[str, dict[str, Any]] = {}
        self.load()

    def load(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                self._values = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                self._values = {}

    def save(self) -> None:
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(
            json.dumps(self._values, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temp, self.path)

    def put(self, record_id: str, package: dict[str, Any]) -> None:
        self._values[record_id] = package
        self.save()

    def get(self, record_id: str) -> dict[str, Any] | None:
        return self._values.get(record_id)

    def list_ids(self) -> list[str]:
        return list(self._values.keys())


class AppContext:
    def __init__(self, settings: Settings):
        self.settings = settings
        settings.ensure_directories()
        self.backend: CPABEBackend = build_backend(settings)
        self.chain = HashChain(settings.data_dir / "chain.json", settings.chain_difficulty)
        self.ciphers = CipherStore(settings.data_dir / "ciphertexts.json")

    def initialize(self) -> None:
        self.backend.setup()

    def encrypt(self, plaintext: str, policy: str, metadata: dict[str, Any]) -> dict[str, Any]:
        package = self.backend.encrypt(plaintext, policy, metadata)
        record_id = package["record_id"]
        payload = {
            "record_id": record_id,
            "backend": self.backend.name,
            "policy": policy,
            "attributes": package["attributes"],
            "cipher_hash": canonical_hash(package),
            "metadata": metadata,
        }
        block = self.chain.add_record(payload)
        self.ciphers.put(record_id, package)
        return {
            "record_id": record_id,
            "policy": policy,
            "attributes": package["attributes"],
            "chain_index": block["index"],
            "chain_hash": block["hash"],
            "created_at": package["created_at"],
        }

    def decrypt(self, record_id: str, user_id: str) -> tuple[str, bool]:
        valid, broken = self.chain.verify()
        if not valid:
            raise AccessDenied(
                f"chain integrity check failed for blocks: {broken}; decryption blocked"
            )
        package = self.ciphers.get(record_id)
        if package is None:
            raise AccessDenied(f"record {record_id!r} was not found")
        plaintext = self.backend.decrypt(package, user_id)
        return plaintext, True

