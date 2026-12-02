from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class PolicyValidateRequest(BaseModel):
    policy: str = Field(min_length=1)
    attributes: list[str] = Field(default_factory=list)


class PolicyValidateResponse(BaseModel):
    valid: bool
    policy: str
    attributes_in_policy: list[str]
    satisfied: bool
    normalized_policy: str


class IssueKeyRequest(BaseModel):
    attributes: list[str] = Field(default_factory=list)


class IssueKeyResponse(BaseModel):
    user_id: str
    issued_attributes: list[str]
    message: str


class EncryptRequest(BaseModel):
    data: str = Field(min_length=1)
    policy: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EncryptResponse(BaseModel):
    record_id: str
    policy: str
    attributes: list[str]
    chain_index: int
    chain_hash: str
    created_at: str


class DecryptRequest(BaseModel):
    record_id: str
    user_id: str


class DecryptResponse(BaseModel):
    success: bool
    record_id: str
    user_id: str
    data: Optional[str] = None
    reason: Optional[str] = None
    chain_verified: bool


class AttackRequest(BaseModel):
    attack_type: str = Field(default="all", pattern="^(all|policy_bypass|attribute_forgery|chain_tamper)$")
    record_id: Optional[str] = None
    user_id: Optional[str] = None
    claimed_attributes: list[str] = Field(default_factory=list)


class AttackResult(BaseModel):
    attack: str
    expected: str
    observed: str
    success: bool
    detail: str


class AttackResponse(BaseModel):
    results: list[AttackResult]
    summary: dict[str, int]


class ChainVerifyResponse(BaseModel):
    valid: bool
    blocks: int
    broken_blocks: list[int]
    last_hash: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    cpabe_backend: str
    chain_blocks: int
    chain_valid: bool

