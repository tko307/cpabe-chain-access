from __future__ import annotations

import base64
import json
import os
import pickle
import time
import uuid

from app.config import Settings
from app.core.cpabe.backend import AccessDenied, CPABEBackend
from app.core.policy import collect_attributes, parse_policy


class CharmCPABEBackend(CPABEBackend):
    name = "charm"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.authority_file = settings.keys_dir / "charm_authority.b64"
        self.user_file = settings.data_dir / "charm_user_keys.json"
        self._authority: tuple[object, object] | None = None
        self._hybrid = None

    def setup(self) -> None:
        self.settings.ensure_directories()
        try:
            from charm.adapters.abenc_adapt_hybrid import HybridABEnc
            from charm.schemes.abenc.abenc_bsw07 import CPabe_BSW07
            from charm.toolbox.pairinggroup import PairingGroup
        except ImportError as exc:
            raise RuntimeError(
                "Charm-Crypto is not installed. Run scripts/install_charm_ubuntu.sh "
                "or set CPABE_BACKEND=compat."
            ) from exc

        group = PairingGroup("SS512")
        scheme = CPabe_BSW07(group)
        self._hybrid = HybridABEnc(scheme, group)
        self._load_authority()

    def _load_authority(self) -> None:
        if self.authority_file.exists():
            self._authority = self._unpickle(self.authority_file.read_text(encoding="ascii"))
            return
        assert self._hybrid is not None
        public_key, master_key = self._hybrid.setup()
        self._authority = (public_key, master_key)
        self.authority_file.write_text(self._pickle(self._authority), encoding="ascii")

    def _pickle(self, value: object) -> str:
        return base64.b64encode(pickle.dumps(value)).decode("ascii")

    def _unpickle(self, value: str):
        return pickle.loads(base64.b64decode(value.encode("ascii")))

    def _load_user_keys(self) -> dict[str, dict[str, str]]:
        if self.user_file.exists():
            return json.loads(self.user_file.read_text(encoding="utf-8"))
        return {}

    def _save_user_keys(self, value: dict[str, dict[str, str]]) -> None:
        self.user_file.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")

    def issue_keys(self, user_id: str, attributes: list[str]) -> list[str]:
        assert self._hybrid is not None and self._authority is not None
        public_key, master_key = self._authority
        secret_key = self._hybrid.keygen(public_key, master_key, attributes)
        users = self._load_user_keys()
        current = users.setdefault(user_id, {})
        current["attributes"] = sorted(set(attributes))
        current["secret_key"] = self._pickle(secret_key)
        self._save_user_keys(users)
        return list(current["attributes"])

    def get_user_attributes(self, user_id: str) -> list[str]:
        user = self._load_user_keys().get(user_id, {})
        return list(user.get("attributes", []))

    def encrypt(self, plaintext: str, policy: str, metadata: dict | None = None) -> dict:
        assert self._hybrid is not None and self._authority is not None
        public_key, _ = self._authority
        node = parse_policy(policy)
        attributes = collect_attributes(node)
        ciphertext = self._hybrid.encrypt(public_key, plaintext.encode("utf-8"), policy)
        return {
            "engine": self.name,
            "version": 1,
            "record_id": uuid.uuid4().hex,
            "policy": policy,
            "attributes": attributes,
            "blob": self._pickle(ciphertext),
            "metadata": metadata or {},
            "created_at": time.time(),
        }

    def decrypt(self, package: dict, user_id: str) -> str:
        assert self._hybrid is not None and self._authority is not None
        public_key, _ = self._authority
        user = self._load_user_keys().get(user_id)
        if not user:
            raise AccessDenied(f"user {user_id!r} has no issued attribute keys")
        secret_key = self._unpickle(user["secret_key"])
        try:
            plaintext = self._hybrid.decrypt(
                public_key, secret_key, self._unpickle(package["blob"])
            )
        except Exception as exc:
            raise AccessDenied("decryption failed or access policy was not satisfied") from exc
        return plaintext.decode("utf-8")

