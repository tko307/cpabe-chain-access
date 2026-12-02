import pytest

from app.core.policy import (
    PolicyError,
    collect_attributes,
    evaluate_policy,
    format_policy,
    parse_policy,
)


def test_parse_and_evaluate_policy():
    node = parse_policy('("department:dispatch" and "role:operator") or "role:auditor"')
    assert evaluate_policy(node, {"department:dispatch", "role:operator"}) is True
    assert evaluate_policy(node, {"department:dispatch"}) is False
    assert evaluate_policy(node, {"role:auditor"}) is True
    assert collect_attributes(node) == [
        "department:dispatch",
        "role:operator",
        "role:auditor",
    ]


def test_threshold_policy():
    node = parse_policy('threshold(2, "role:operator", "role:auditor", "clearance:level3")')
    assert evaluate_policy(node, {"role:operator", "clearance:level3"}) is True
    assert evaluate_policy(node, {"role:operator"}) is False


def test_nested_threshold():
    policy = '("department:dispatch" and threshold(1, "role:operator", "role:auditor"))'
    node = parse_policy(policy)
    assert evaluate_policy(node, {"department:dispatch", "role:auditor"}) is True
    assert evaluate_policy(node, {"role:operator"}) is False


def test_invalid_threshold():
    with pytest.raises(PolicyError):
        parse_policy('threshold(3, "a", "b")')


def test_invalid_syntax():
    with pytest.raises(PolicyError):
        parse_policy('("a" and)')


def test_format_round_trip():
    policy = '("department:dispatch" and threshold(1, "role:operator", "role:auditor"))'
    formatted = format_policy(parse_policy(policy))
    assert parse_policy(formatted)

