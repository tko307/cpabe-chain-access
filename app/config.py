from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Settings:
    app_name: str = "CP-ABE Dispatch Data Sharing"
    version: str = "1.0.0"
    host: str = "0.0.0.0"
    port: int = 1738
    data_dir: Path = PROJECT_ROOT / "data"
    keys_dir: Path = PROJECT_ROOT / "keys"
    static_dir: Path = PROJECT_ROOT / "app" / "static"
    backend: str = "compat"
    auth_secret: str = "dev-only-change-me"
    chain_difficulty: int = 2
    default_attributes: tuple[str, ...] = (
        "department:dispatch",
        "role:operator",
        "role:auditor",
        "clearance:level2",
        "clearance:level3",
        "region:east",
        "region:west",
        "device:rtu",
        "device:meter",
    )

    @classmethod
    def from_env(cls) -> "Settings":
        data_dir = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data")))
        keys_dir = Path(os.getenv("KEYS_DIR", str(PROJECT_ROOT / "keys")))
        static_dir = Path(os.getenv("STATIC_DIR", str(PROJECT_ROOT / "app" / "static")))
        return cls(
            app_name=os.getenv("APP_NAME", cls.app_name),
            version=os.getenv("APP_VERSION", cls.version),
            host=os.getenv("APP_HOST", cls.host),
            port=int(os.getenv("APP_PORT", "1738")),
            data_dir=data_dir,
            keys_dir=keys_dir,
            static_dir=static_dir,
            backend=os.getenv("CPABE_BACKEND", cls.backend),
            auth_secret=os.getenv("AUTH_SECRET", cls.auth_secret),
            chain_difficulty=int(os.getenv("CHAIN_DIFFICULTY", "2")),
        )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.keys_dir.mkdir(parents=True, exist_ok=True)
        self.static_dir.mkdir(parents=True, exist_ok=True)

