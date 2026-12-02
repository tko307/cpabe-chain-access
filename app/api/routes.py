from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Request

from app.core.chain import canonical_hash
from app.core.cpabe import AccessDenied
from app.core.policy import PolicyError, collect_attributes, evaluate_policy, format_policy, parse_policy
from app.models import (
    AttackRequest,
    AttackResponse,
    AttackResult,
    ChainVerifyResponse,
    DecryptRequest,
    DecryptResponse,
    EncryptRequest,
    EncryptResponse,
    HealthResponse,
    IssueKeyRequest,
    IssueKeyResponse,
    PolicyValidateRequest,
    PolicyValidateResponse,
)


router = APIRouter(prefix="/api")


def _context(request: Request):
    return request.app.state.context


def _find_demo_record(context) -> dict:
    if context.ciphers.list_ids():
        record_id = context.ciphers.list_ids()[-1]
        package = context.ciphers.get(record_id)
        return {"record_id": record_id, "package": package}
    return context.encrypt(
        "华东调度中心 2026-12-01 10:00 主变有功 128.4 MW",
        '("department:dispatch" and "role:operator" and "clearance:level3") or "role:auditor"',
        {"source": "attack-demo", "data_class": "dispatch"},
    )


def _make_strict_demo_record(context) -> dict:
    return context.encrypt(
        "攻击测试专用调度数据：主变有功 128.4 MW，禁止越权访问",
        '("department:dispatch" and "role:operator" and "clearance:level3") or "role:auditor"',
        {"source": "attack-demo", "data_class": "dispatch", "strict": True},
    )


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    context = _context(request)
    valid, _ = context.chain.verify()
    return HealthResponse(
        status="ok",
        app=context.settings.app_name,
        version=context.settings.version,
        cpabe_backend=context.backend.name,
        chain_blocks=len(context.chain.blocks),
        chain_valid=valid,
    )


@router.get("/attributes")
def list_attributes(request: Request) -> list[str]:
    context = _context(request)
    return list(context.settings.default_attributes)


@router.post("/policy/validate", response_model=PolicyValidateResponse)
def validate_policy(payload: PolicyValidateRequest) -> PolicyValidateResponse:
    try:
        node = parse_policy(payload.policy)
    except PolicyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    attributes = collect_attributes(node)
    return PolicyValidateResponse(
        valid=True,
        policy=payload.policy,
        attributes_in_policy=attributes,
        satisfied=evaluate_policy(node, set(payload.attributes)),
        normalized_policy=format_policy(node),
    )


@router.post("/users/{user_id}/keys", response_model=IssueKeyResponse)
def issue_keys(user_id: str, payload: IssueKeyRequest, request: Request) -> IssueKeyResponse:
    context = _context(request)
    issued = context.backend.issue_keys(user_id, payload.attributes)
    return IssueKeyResponse(
        user_id=user_id,
        issued_attributes=issued,
        message="attribute keys issued successfully",
    )


@router.post("/encrypt", response_model=EncryptResponse)
def encrypt(payload: EncryptRequest, request: Request) -> EncryptResponse:
    context = _context(request)
    try:
        result = context.encrypt(payload.data, payload.policy, payload.metadata)
    except PolicyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return EncryptResponse(
        record_id=result["record_id"],
        policy=result["policy"],
        attributes=result["attributes"],
        chain_index=result["chain_index"],
        chain_hash=result["chain_hash"],
        created_at=str(result["created_at"]),
    )


@router.post("/decrypt", response_model=DecryptResponse)
def decrypt(payload: DecryptRequest, request: Request) -> DecryptResponse:
    context = _context(request)
    try:
        plaintext, chain_verified = context.decrypt(payload.record_id, payload.user_id)
        return DecryptResponse(
            success=True,
            record_id=payload.record_id,
            user_id=payload.user_id,
            data=plaintext,
            chain_verified=chain_verified,
        )
    except AccessDenied as exc:
        valid, _ = context.chain.verify()
        return DecryptResponse(
            success=False,
            record_id=payload.record_id,
            user_id=payload.user_id,
            reason=str(exc),
            chain_verified=valid,
        )


@router.get("/records")
def list_records(request: Request) -> list[dict]:
    context = _context(request)
    records = []
    for block in context.chain.blocks:
        if block["index"] == 0:
            continue
        payload = block["payload"]
        records.append(
            {
                "record_id": payload.get("record_id"),
                "chain_index": block["index"],
                "policy": payload.get("policy"),
                "attributes": payload.get("attributes"),
                "metadata": payload.get("metadata", {}),
                "cipher_hash": payload.get("cipher_hash"),
                "block_hash": block.get("hash"),
                "timestamp": block.get("timestamp"),
            }
        )
    return records


@router.get("/records/{record_id}")
def get_record(record_id: str, request: Request) -> dict:
    context = _context(request)
    for block in context.chain.blocks:
        payload = block.get("payload", {})
        if payload.get("record_id") == record_id:
            package = context.ciphers.get(record_id)
            return {
                "record_id": record_id,
                "chain_index": block["index"],
                "policy": payload.get("policy"),
                "attributes": payload.get("attributes"),
                "metadata": payload.get("metadata", {}),
                "cipher_hash": payload.get("cipher_hash"),
                "block_hash": block.get("hash"),
                "timestamp": block.get("timestamp"),
                "package_engine": package.get("engine") if package else None,
            }
    raise HTTPException(status_code=404, detail="record not found")


@router.get("/chain/verify", response_model=ChainVerifyResponse)
def verify_chain(request: Request) -> ChainVerifyResponse:
    context = _context(request)
    valid, broken = context.chain.verify()
    return ChainVerifyResponse(
        valid=valid,
        blocks=len(context.chain.blocks),
        broken_blocks=broken,
        last_hash=context.chain.last_hash,
    )


@router.post("/attacks/simulate", response_model=AttackResponse)
def simulate_attacks(payload: AttackRequest, request: Request) -> AttackResponse:
    context = _context(request)
    results: list[AttackResult] = []

    if payload.attack_type in {"all", "policy_bypass"}:
        record = _make_strict_demo_record(context)
        record_id = payload.record_id or record["record_id"]
        user_id = payload.user_id or f"bypass-{uuid.uuid4().hex[:8]}"
        context.backend.issue_keys(
            user_id,
            ["department:dispatch", "role:operator", "clearance:level2", "region:east"],
        )
        observed = "blocked"
        try:
            context.decrypt(record_id, user_id)
            observed = "decrypted"
        except AccessDenied:
            observed = "blocked"
        results.append(
            AttackResult(
                attack="policy_bypass",
                expected="blocked",
                observed=observed,
                success=observed != "blocked",
                detail=f"user={user_id}, record={record_id}",
            )
        )

    if payload.attack_type in {"all", "attribute_forgery"}:
        user_id = "attribute-forger"
        issued = context.backend.issue_keys(user_id, ["department:dispatch"])
        claimed = payload.claimed_attributes or ["department:dispatch", "role:auditor"]
        forged = sorted(set(claimed) - set(issued))
        observed = "rejected" if forged else "accepted"
        results.append(
            AttackResult(
                attack="attribute_forgery",
                expected="rejected",
                observed=observed,
                success=observed != "rejected",
                detail=f"issued={issued}, claimed={claimed}, forged={forged}",
            )
        )

    if payload.attack_type in {"all", "chain_tamper"}:
        if len(context.chain.blocks) < 2:
            _find_demo_record(context)
        index = len(context.chain.blocks) - 1
        original = dict(context.chain.blocks[index])
        context.chain.tamper(index, {"tampered": True, "record_id": "forged"})
        valid, broken = context.chain.verify()
        context.chain.blocks[index] = original
        observed = "detected" if not valid else "undetected"
        results.append(
            AttackResult(
                attack="chain_tamper",
                expected="detected",
                observed=observed,
                success=observed != "detected",
                detail=f"tampered block={index}, broken={broken}",
            )
        )

    summary = {"total": len(results), "blocked": sum(1 for item in results if not item.success)}
    return AttackResponse(results=results, summary=summary)

