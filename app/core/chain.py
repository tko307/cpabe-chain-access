from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_hash(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class HashChain:
    def __init__(self, data_file: Path, difficulty: int = 2):
        self.data_file = data_file
        self.difficulty = difficulty
        self._lock = threading.RLock()
        self.blocks: list[dict[str, Any]] = []
        self.load()

    def load(self) -> None:
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        if self.data_file.exists():
            try:
                value = json.loads(self.data_file.read_text(encoding="utf-8"))
                self.blocks = value.get("blocks", [])
                return
            except (OSError, json.JSONDecodeError):
                self.blocks = []
        self.blocks = [self._genesis_block()]
        self.save()

    def save(self) -> None:
        temp = self.data_file.with_suffix(self.data_file.suffix + ".tmp")
        temp.write_text(
            json.dumps({"blocks": self.blocks}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temp, self.data_file)

    def _genesis_block(self) -> dict[str, Any]:
        block = {
            "index": 0,
            "timestamp": time.time(),
            "payload": {"type": "genesis", "message": "dispatch-data-chain"},
            "previous_hash": "0" * 64,
            "nonce": 0,
        }
        block["payload_hash"] = canonical_hash(block["payload"])
        block["hash"] = self._mine(block)
        return block

    def _mine(self, block: dict[str, Any]) -> str:
        prefix = "0" * self.difficulty
        nonce = 0
        while True:
            block["nonce"] = nonce
            digest = self._block_hash(block)
            if digest.startswith(prefix):
                return digest
            nonce += 1

    def _block_hash(self, block: dict[str, Any]) -> str:
        header = {
            "index": block["index"],
            "timestamp": block["timestamp"],
            "payload_hash": block["payload_hash"],
            "previous_hash": block["previous_hash"],
            "nonce": block["nonce"],
        }
        return canonical_hash(header)

    def add_record(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            previous = self.blocks[-1]
            block = {
                "index": len(self.blocks),
                "timestamp": time.time(),
                "payload": payload,
                "previous_hash": previous["hash"],
                "nonce": 0,
            }
            block["payload_hash"] = canonical_hash(payload)
            block["hash"] = self._mine(block)
            self.blocks.append(block)
            self.save()
            return dict(block)

    def verify(self) -> tuple[bool, list[int]]:
        with self._lock:
            broken: list[int] = []
            previous_hash = "0" * 64
            for block in self.blocks:
                if block["index"] == 0:
                    if block["previous_hash"] != previous_hash:
                        broken.append(block["index"])
                else:
                    if block["previous_hash"] != previous_hash:
                        broken.append(block["index"])
                if canonical_hash(block["payload"]) != block.get("payload_hash"):
                    broken.append(block["index"])
                if self._block_hash(block) != block.get("hash"):
                    broken.append(block["index"])
                previous_hash = block.get("hash", "")
            unique = sorted(set(broken))
            return not unique, unique

    def tamper(self, index: int, new_payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if index < 0 or index >= len(self.blocks):
                raise IndexError("block index out of range")
            block = self.blocks[index]
            block["payload"] = new_payload
            block["payload_hash"] = canonical_hash(new_payload)
            # Intentionally do not re-mine subsequent blocks or this block.
            return dict(block)

    def to_dict(self) -> dict[str, Any]:
        with self._lock:
            return {"blocks": [dict(block) for block in self.blocks]}

    @property
    def last_hash(self) -> str:
        return str(self.blocks[-1]["hash"]) if self.blocks else ""

