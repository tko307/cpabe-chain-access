from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_app(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path / "data",
        keys_dir=tmp_path / "keys",
        backend="compat",
        chain_difficulty=0,
    )
    return create_app(settings)


def test_health_and_encrypt_decrypt(tmp_path):
    app = make_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["cpabe_backend"] == "compat"

        client.post(
            "/api/users/operator-east/keys",
            json={
                "attributes": [
                    "department:dispatch",
                    "role:operator",
                    "clearance:level3",
                    "region:east",
                ]
            },
        )
        response = client.post(
            "/api/encrypt",
            json={
                "data": "华东调度数据",
                "policy": '("department:dispatch" and "role:operator" and "clearance:level3") or "role:auditor"',
                "metadata": {"source": "test"},
            },
        )
        assert response.status_code == 200
        record_id = response.json()["record_id"]

        decrypted = client.post(
            "/api/decrypt",
            json={"record_id": record_id, "user_id": "operator-east"},
        )
        assert decrypted.status_code == 200
        assert decrypted.json()["success"] is True
        assert decrypted.json()["data"] == "华东调度数据"


def test_attack_simulation(tmp_path):
    app = make_app(tmp_path)
    with TestClient(app) as client:
        response = client.post("/api/attacks/simulate", json={"attack_type": "all"})
        assert response.status_code == 200
        payload = response.json()
        assert payload["summary"]["total"] == 3
        assert payload["summary"]["blocked"] == 3


def test_policy_validation(tmp_path):
    app = make_app(tmp_path)
    with TestClient(app) as client:
        response = client.post(
            "/api/policy/validate",
            json={
                "policy": 'threshold(2, "role:operator", "role:auditor", "clearance:level3")',
                "attributes": ["role:operator", "clearance:level3"],
            },
        )
        assert response.status_code == 200
        assert response.json()["satisfied"] is True

