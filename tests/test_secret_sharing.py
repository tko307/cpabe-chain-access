import pytest

from app.core.secret_sharing import reconstruct_secret, split_secret


def test_threshold_reconstruction():
    secret = b"dispatch-key-1234567890"
    shares = split_secret(list(secret), total=5, threshold=3)
    assert len(shares) == 5
    recovered = reconstruct_secret([(1, shares[0]), (3, shares[2]), (5, shares[4])], 3)
    assert bytes(recovered) == secret


def test_and_style_reconstruction_requires_all_shares():
    secret = b"and-secret"
    shares = split_secret(list(secret), total=3, threshold=3)
    with pytest.raises(ValueError):
        reconstruct_secret([(1, shares[0]), (2, shares[1])], 3)
    assert bytes(
        reconstruct_secret([(1, shares[0]), (2, shares[1]), (3, shares[2])], 3)
    ) == secret


def test_invalid_share_length():
    with pytest.raises(ValueError):
        reconstruct_secret([(1, [1]), (2, [1, 2])], 2)

