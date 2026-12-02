import pytest

from app.config import Settings
from app.core.cpabe import AccessDenied
from app.core.cpabe.compat_backend import CompatCPABEBackend


@pytest.fixture()
def backend(tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        keys_dir=tmp_path / "keys",
        backend="compat",
        chain_difficulty=0,
    )
    instance = CompatCPABEBackend(settings)
    instance.setup()
    return instance


def test_encrypt_decrypt_success(backend):
    backend.issue_keys(
        "operator-east",
        ["department:dispatch", "role:operator", "clearance:level3", "region:east"],
    )
    package = backend.encrypt(
        "华东主变有功 128.4 MW",
        '("department:dispatch" and "role:operator" and "clearance:level3") or "role:auditor"',
    )
    assert backend.decrypt(package, "operator-east") == "华东主变有功 128.4 MW"


def test_encrypt_decrypt_denied(backend):
    backend.issue_keys("operator-west", ["department:dispatch", "role:operator", "region:west"])
    package = backend.encrypt(
        "secret",
        '("department:dispatch" and "role:operator" and "clearance:level3") or "role:auditor"',
    )
    with pytest.raises(AccessDenied):
        backend.decrypt(package, "operator-west")


def test_threshold_encrypt_decrypt(backend):
    backend.issue_keys("limited", ["role:operator", "clearance:level3"])
    package = backend.encrypt(
        "threshold secret",
        'threshold(2, "role:operator", "role:auditor", "clearance:level3")',
    )
    assert backend.decrypt(package, "limited") == "threshold secret"

