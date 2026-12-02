from __future__ import annotations

import re
from dataclasses import dataclass


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    position: int


@dataclass
class PolicyNode:
    kind: str
    value: str | int | None = None
    children: list["PolicyNode"] | None = None


_TOKEN_RE = re.compile(
    r"""
    \s*
    (?:
        (?P<THRESHOLD>threshold)
        |(?P<AND>and)
        |(?P<OR>or)
        |(?P<NUMBER>\d+)
        |(?P<LPAREN>\()
        |(?P<RPAREN>\))
        |(?P<COMMA>,)
        |(?P<ATTR>"(?:\\.|[^"])*"|'(?:\\.|[^'])*'|[A-Za-z_][A-Za-z0-9_:.-]*)
    )
    """,
    re.VERBOSE,
)


def _tokenize(policy: str) -> list[Token]:
    tokens: list[Token] = []
    pos = 0
    while pos < len(policy):
        match = _TOKEN_RE.match(policy, pos)
        if not match:
            raise PolicyError(f"invalid policy near position {pos}: {policy[pos:pos + 12]!r}")
        pos = match.end()
        kind = match.lastgroup
        value = match.group()
        tokens.append(Token(kind=kind, value=value, position=match.start()))
    tokens.append(Token(kind="EOF", value="", position=len(policy)))
    return tokens


def _normalize_attribute(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
        raw = raw[1:-1]
        raw = raw.replace("\\" + raw[0], raw[0])
    if not raw:
        raise PolicyError("empty attribute name is not allowed")
    return raw


class _Parser:
    def __init__(self, policy: str):
        self.policy = policy
        self.tokens = _tokenize(policy)
        self.index = 0

    def _peek(self) -> Token:
        return self.tokens[self.index]

    def _accept(self, kind: str) -> Token | None:
        token = self._peek()
        if token.kind == kind:
            self.index += 1
            return token
        return None

    def _expect(self, kind: str) -> Token:
        token = self._accept(kind)
        if token is None:
            actual = self._peek()
            raise PolicyError(
                f"expected {kind} at position {actual.position}, got {actual.kind or actual.value!r}"
            )
        return token

    def parse(self) -> PolicyNode:
        node = self._parse_or()
        if self._peek().kind != "EOF":
            token = self._peek()
            raise PolicyError(f"unexpected token {token.value!r} at position {token.position}")
        return node

    def _parse_or(self) -> PolicyNode:
        children = [self._parse_and()]
        while self._accept("OR"):
            children.append(self._parse_and())
        if len(children) == 1:
            return children[0]
        return PolicyNode(kind="or", children=children)

    def _parse_and(self) -> PolicyNode:
        children = [self._parse_unary()]
        while self._accept("AND"):
            children.append(self._parse_unary())
        if len(children) == 1:
            return children[0]
        return PolicyNode(kind="and", children=children)

    def _parse_unary(self) -> PolicyNode:
        if self._accept("LPAREN"):
            node = self._parse_or()
            self._expect("RPAREN")
            return node
        if self._accept("THRESHOLD"):
            return self._parse_threshold()
        token = self._accept("ATTR")
        if token is None:
            actual = self._peek()
            raise PolicyError(
                f"expected attribute or '(' at position {actual.position}, got {actual.value!r}"
            )
        return PolicyNode(kind="attr", value=_normalize_attribute(token.value))

    def _parse_threshold(self) -> PolicyNode:
        self._expect("LPAREN")
        number = self._expect("NUMBER")
        threshold = int(number.value)
        self._expect("COMMA")
        children: list[PolicyNode] = []
        if self._accept("RPAREN"):
            raise PolicyError("threshold policy needs at least one attribute")
        while True:
            children.append(self._parse_unary())
            if self._accept("COMMA"):
                continue
            break
        self._expect("RPAREN")
        if threshold < 1 or threshold > len(children):
            raise PolicyError(
                f"threshold {threshold} is invalid for {len(children)} child expression(s)"
            )
        return PolicyNode(kind="threshold", value=threshold, children=children)


def parse_policy(policy: str) -> PolicyNode:
    if not policy.strip():
        raise PolicyError("policy cannot be empty")
    return _Parser(policy).parse()


def evaluate_policy(node: PolicyNode, attributes: set[str] | list[str]) -> bool:
    attr_set = set(attributes)
    if node.kind == "attr":
        return str(node.value) in attr_set
    if node.kind == "and":
        return all(evaluate_policy(child, attr_set) for child in node.children or [])
    if node.kind == "or":
        return any(evaluate_policy(child, attr_set) for child in node.children or [])
    if node.kind == "threshold":
        total = sum(1 for child in node.children or [] if evaluate_policy(child, attr_set))
        return total >= int(node.value)
    raise PolicyError(f"unknown policy node type: {node.kind}")


def collect_attributes(node: PolicyNode) -> list[str]:
    result: list[str] = []

    def visit(current: PolicyNode) -> None:
        if current.kind == "attr":
            value = str(current.value)
            if value not in result:
                result.append(value)
            return
        for child in current.children or []:
            visit(child)

    visit(node)
    return result


def _quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def format_policy(node: PolicyNode) -> str:
    if node.kind == "attr":
        return _quote(str(node.value))
    if node.kind in {"and", "or"}:
        joiner = f" {node.kind} "
        return "(" + joiner.join(format_policy(child) for child in node.children or []) + ")"
    if node.kind == "threshold":
        args = ", ".join(format_policy(child) for child in node.children or [])
        return f"threshold({int(node.value)}, {args})"
    raise PolicyError(f"unknown policy node type: {node.kind}")

