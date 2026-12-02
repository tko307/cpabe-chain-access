from __future__ import annotations

import secrets


_FIELD = 257


def _eval_polynomial(coefficients: list[int], x: int) -> int:
    result = 0
    power = 1
    for coefficient in coefficients:
        result = (result + coefficient * power) % _FIELD
        power = (power * x) % _FIELD
    return result


def split_secret(secret: list[int], total: int, threshold: int) -> list[list[int]]:
    if threshold < 1 or threshold > total:
        raise ValueError("threshold must satisfy 1 <= threshold <= total")
    if not secret:
        raise ValueError("secret cannot be empty")

    shares = [[0] * len(secret) for _ in range(total)]
    for position, value in enumerate(secret):
        coefficients = [value] + [secrets.randbelow(_FIELD) for _ in range(threshold - 1)]
        for x in range(1, total + 1):
            shares[x - 1][position] = _eval_polynomial(coefficients, x)
    return shares


def _interpolate_byte(points: list[tuple[int, int]]) -> int:
    result = 0
    for i, (x_i, y_i) in enumerate(points):
        numerator = 1
        denominator = 1
        for j, (x_j, _) in enumerate(points):
            if i == j:
                continue
            numerator = (numerator * (-x_j)) % _FIELD
            denominator = (denominator * (x_i - x_j)) % _FIELD
        lagrange = numerator * pow(denominator, _FIELD - 2, _FIELD)
        result = (result + y_i * lagrange) % _FIELD
    return result


def reconstruct_secret(shares: list[tuple[int, list[int]]], threshold: int) -> list[int]:
    if len(shares) < threshold:
        raise ValueError(f"need at least {threshold} shares, got {len(shares)}")
    if not shares:
        raise ValueError("shares cannot be empty")

    length = len(shares[0][1])
    if any(len(share) != length for _, share in shares):
        raise ValueError("all shares must have the same length")

    chosen = shares[:threshold]
    result = [0] * length
    for position in range(length):
        points = [(x, share[position]) for x, share in chosen]
        result[position] = _interpolate_byte(points)
    return result

