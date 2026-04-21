import hashlib
import json
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from shared.database import get_db
from shared.models import WSPRecord
from shared.schemas import WSPListResponse, WSPRecordOut, ChainVerifyResponse
from auth.rbac import require_permission
from auth.jwt import CurrentUser

router = APIRouter()


@router.get("", response_model=WSPListResponse)
async def list_wsp(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = require_permission("read_wsp"),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count()).select_from(WSPRecord))).scalar()
    rows = (await db.execute(
        select(WSPRecord).order_by(WSPRecord.review_timestamp.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )).scalars().all()

    return WSPListResponse(
        items=[WSPRecordOut(
            id=r.id, exception_id=r.exception_id, rule_cited=r.rule_cited,
            reviewer_role=r.reviewer_role, review_timestamp=r.review_timestamp,
            disposition=r.disposition, hash_chain_prev=r.hash_chain_prev,
            record_hash=r.record_hash, corpus_version=r.corpus_version,
            override_notes=r.override_notes, wsp_json=r.wsp_json or {},
        ) for r in rows],
        total=total,
    )


@router.get("/chain-verify", response_model=ChainVerifyResponse)
async def verify_chain(
    user: CurrentUser = require_permission("read_wsp"),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(
        select(WSPRecord).order_by(WSPRecord.review_timestamp)
    )).scalars().all()

    broken = 0
    prev_hash = "0" * 64

    for r in rows:
        if r.hash_chain_prev != prev_hash:
            broken += 1
        data = r.wsp_json or {}
        computed = hashlib.sha256(
            json.dumps({**data, "hash_chain_prev": r.hash_chain_prev}, sort_keys=True).encode()
        ).hexdigest()
        if computed != r.record_hash:
            broken += 1
        prev_hash = r.record_hash

    return ChainVerifyResponse(
        verified=broken == 0,
        records_checked=len(rows),
        broken_links=broken,
        detail=None if broken == 0 else f"{broken} integrity issue(s) detected",
    )
