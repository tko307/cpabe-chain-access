from app.core.chain import HashChain, canonical_hash


def test_chain_add_and_verify(tmp_path):
    chain = HashChain(tmp_path / "chain.json", difficulty=0)
    chain.add_record({"record_id": "r1", "cipher_hash": canonical_hash({"x": 1})})
    chain.add_record({"record_id": "r2", "cipher_hash": canonical_hash({"x": 2})})
    assert len(chain.blocks) == 3
    valid, broken = chain.verify()
    assert valid is True
    assert broken == []


def test_chain_tamper_detection(tmp_path):
    chain = HashChain(tmp_path / "chain.json", difficulty=0)
    chain.add_record({"record_id": "r1", "cipher_hash": canonical_hash({"x": 1})})
    chain.tamper(1, {"record_id": "forged"})
    valid, broken = chain.verify()
    assert valid is False
    assert 1 in broken

