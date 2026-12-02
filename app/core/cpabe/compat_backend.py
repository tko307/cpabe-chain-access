from __future__ import annotations

import base64
import json
import os
import threading
import time
import uuid
from pathlib import Path

from Crypto.Cipher import AES, PKCS1_OAEP
from Crypto.PublicKey import RSA
from Crypto.Random import get_random_bytes

from app.config import Settings
from app.core.cpabe.backend import AccessDenied, CPABEBackend
from app.core.policy import PolicyNode, collect_attributes, parse_policy
from app.core.secret_sharing import reconstruct_secret, split_secret


class CompatCPABEBackend(CPABEBackend):
    name = "compat"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.authority_file = settings.keys_dir / "authority.json"
        self.user_file = settings.data_dir / "user_keys.json"
        self._lock = threading.RLock()
        self._authority: dict[str, dict[str, str]] = {}
        self._users: dict[str, dict[str, object]] = {}

    def setup(self) -> None:
        self.settings.ensure_directories()
        self._load_authority()
        self._load_users()

    def _load_json(self, path: Path, default: dict) -> dict:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return default
        return default

    def _save_json(self, path: Path, value: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, path)

    def _load_authority(self) -> None:
        value = self._load_json(self.authority_file, {})
        self._authority = value.get("attributes", {})

    def _save_authority(self) -> None:
        self._save_json(self.authority_file, {"attributes": self._authority})

    def _load_users(self) -> None:
        self._users = self._load_json(self.user_file, {})

    def _save_users(self) -> None:
        self._save_json(self.user_file, self._users)

    def _ensure_attribute_keys(self, attributes: list[str]) -> None:
        changed = False
        for attribute in attributes:
            if attribute not in self._authority:
                key = RSA.generate(2048)
                self._authority[attribute] = {
                    "public_pem": key.publickey().export_key().decode("ascii"),
                    "private_pem": key.export_key().decode("ascii"),
                }
                changed = True
        if changed:
            self._save_authority()

    def issue_keys(self, user_id: str, attributes: list[str]) -> list[str]:
        with self._lock:
            self._ensure_attribute_keys(attributes)
            issued = sorted(set(attributes))
            current = self._users.setdefault(user_id, {})
            current_attrs = set(current.get("attributes", []))
            current_attrs.update(issued)
            current["attributes"] = sorted(current_attrs)
            private_keys = current.setdefault("private_keys", {})
            for attribute in issued:
                private_keys[attribute] = self._authority[attribute]["private_pem"]
            self._save_users()
            return sorted(current_attrs)

    def get_user_attributes(self, user_id: str) -> list[str]:
        user = self._users.get(user_id, {})
        return list(user.get("attributes", []))

    def encrypt(self, plaintext: str, policy: str, metadata: dict | None = None) -> dict:
        with self._lock:
            node = parse_policy(policy)
            attributes = collect_attributes(node)
            self._ensure_attribute_keys(attributes)

            data_key_bytes = get_random_bytes(32)
            data_key = list(data_key_bytes)
            nonce = get_random_bytes(12)
            cipher = AES.new(data_key_bytes, AES.MODE_GCM, nonce=nonce)
            encrypted, tag = cipher.encrypt_and_digest(plaintext.encode("utf-8"))

            policy_cipher = self._encrypt_node(data_key, node)
            record_id = uuid.uuid4().hex
            package = {
                "engine": self.name,
                "version": 1,
                "record_id": record_id,
                "policy": policy,
                "normalized_policy": self._format_node(node),
                "attributes": attributes,
                "nonce": base64.b64encode(nonce).decode("ascii"),
                "tag": base64.b64encode(tag).decode("ascii"),
                "data": base64.b64encode(encrypted).decode("ascii"),
                "policy_cipher": policy_cipher,
                "metadata": metadata or {},
                "created_at": time.time(),
            }
            return package

    def decrypt(self, package: dict, user_id: str) -> str:
        with self._lock:
            user = self._users.get(user_id)
            if not user:
                raise AccessDenied(f"user {user_id!r} has no issued attribute keys")
            user_private = user.get("private_keys", {})
            node = parse_policy(package["policy"])
            data_key = self._decrypt_node(node, package["policy_cipher"], user_private)
            if data_key is None:
                raise AccessDenied("user attributes do not satisfy the access policy")
            nonce = base64.b64decode(package["nonce"])
            tag = base64.b64decode(package["tag"])
            encrypted = base64.b64decode(package["data"])
            cipher = AES.new(bytes(data_key), AES.MODE_GCM, nonce=nonce)
            try:
                plaintext = cipher.decrypt_and_verify(encrypted, tag)
            except ValueError as exc:
                raise AccessDenied("ciphertext authentication failed") from exc
            return plaintext.decode("utf-8")

    def _encrypt_node(self, secret: list[int], node: PolicyNode) -> dict:
        if node.kind == "attr":
            attribute = str(node.value)
            public_key = RSA.import_key(self._authority[attribute]["public_pem"])
            share_bytes = self._share_to_bytes(secret)
            ciphertext = PKCS1_OAEP.new(public_key).encrypt(share_bytes)
            return {
                "type": "attr",
                "attr": attribute,
                "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
            }

        children = node.children or []
        if node.kind == "and":
            shares = split_secret(secret, len(children), len(children))
            encrypted_children = [
                self._encrypt_node(share, child) for share, child in zip(shares, children)
            ]
            return {"type": "and", "children": encrypted_children}

        if node.kind == "or":
            return {
                "type": "or",
                "children": [self._encrypt_node(secret, child) for child in children],
            }

        if node.kind == "threshold":
            threshold = int(node.value)
            shares = split_secret(secret, len(children), threshold)
            return {
                "type": "threshold",
                "threshold": threshold,
                "children": [
                    self._encrypt_node(share, child)
                    for share, child in zip(shares, children)
                ],
            }
        raise AccessDenied(f"unsupported policy node: {node.kind}")

    @staticmethod
    def _share_to_bytes(secret: list[int]) -> bytes:
        return json.dumps(secret, separators=(",", ":")).encode("ascii")

    @staticmethod
    def _bytes_to_share(value: bytes) -> list[int]:
        return json.loads(value.decode("ascii"))

    def _decrypt_node(
        self, node: PolicyNode, cipher_node: dict, user_private: dict[str, str]
    ) -> list[int] | None:
        if node.kind == "attr":
            attribute = str(cipher_node.get("attr") or node.value)
            private_pem = user_private.get(attribute)
            if not private_pem:
                return None
            private_key = RSA.import_key(private_pem)
            try:
                encrypted = base64.b64decode(cipher_node["ciphertext"])
                return self._bytes_to_share(PKCS1_OAEP.new(private_key).decrypt(encrypted))
            except (ValueError, TypeError, KeyError):
                return None

        children = node.children or []
        cipher_children = cipher_node.get("children", [])
        if node.kind == "and":
            decrypted: list[tuple[int, list[int]]] = []
            for index, (child, child_cipher) in enumerate(
                zip(children, cipher_children), start=1
            ):
                secret = self._decrypt_node(child, child_cipher, user_private)
                if secret is None:
                    return None
                decrypted.append((index, secret))
            return reconstruct_secret(decrypted, len(children))

        if node.kind == "or":
            for child, child_cipher in zip(children, cipher_children):
                secret = self._decrypt_node(child, child_cipher, user_private)
                if secret is not None:
                    return secret
            return None

        if node.kind == "threshold":
            threshold = int(node.value)
            decrypted: list[tuple[int, list[int]]] = []
            for index, (child, child_cipher) in enumerate(
                zip(children, cipher_children), start=1
            ):
                secret = self._decrypt_node(child, child_cipher, user_private)
                if secret is not None:
                    decrypted.append((index, secret))
                    if len(decrypted) >= threshold:
                        break
            if len(decrypted) < threshold:
                return None
            return reconstruct_secret(decrypted, threshold)
        raise AccessDenied(f"unsupported policy node: {node.kind}")

    def _format_node(self, node: PolicyNode) -> str:
        from app.core.policy import format_policy

        return format_policy(node)

