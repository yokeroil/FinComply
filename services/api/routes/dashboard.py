from datetime import date, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from shared.database import get_db
from shared.models import ExceptionRecord, ErrorRateDaily
from shared.schemas import ErrorRateResponse, HeatmapResponse, StatsResponse
from auth.jwt import get_current_user, CurrentUser

router = APIRouter()


@router.get("/error-rate", response_model=ErrorRateResponse)
async def get_error_rate(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    today = date.today()
    d7 = today - timedelta(days=7)
    d30 = today - timedelta(days=30)

    rows = (await db.execute(
        select(ErrorRateDaily)
        .where(ErrorRateDaily.date >= d30)
        .order_by(ErrorRateDaily.date.desc())
    )).scalars().all()

    daily_list = [
        {"date": str(r.date), "rate": float(r.error_rate), "total": r.total_events, "errors": r.error_count}
        for r in rows
    ]

    today_row = next((r for r in rows if str(r.date) == str(today)), None)
    current_rate = float(today_row.error_rate) if today_row else 0.0

    rows_7d = [r for r in rows if r.date >= d7]
    rate_7d = (
        sum(r.error_count for r in rows_7d) / max(sum(r.total_events for r in rows_7d), 1)
        if rows_7d else 0.0
    )
    rate_30d = (
        sum(r.error_count for r in rows) / max(sum(r.total_events for r in rows), 1)
        if rows else 0.0
    )

    return ErrorRateResponse(
        current_rate=current_rate,
        rate_7d=rate_7d,
        rate_30d=rate_30d,
        daily=daily_list,
    )


@router.get("/heatmap", response_model=HeatmapResponse)
async def get_heatmap(
    month: str = None,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    today = date.today()
    if month:
        year, mo = map(int, month.split("-"))
        start = date(year, mo, 1)
    else:
        start = date(today.year, today.month, 1)

    # last day of month
    if start.month == 12:
        end = date(start.year + 1, 1, 1)
    else:
        end = date(start.year, start.month + 1, 1)

    rows = (await db.execute(
        select(ErrorRateDaily)
        .where(and_(ErrorRateDaily.date >= start, ErrorRateDaily.date < end))
        .order_by(ErrorRateDaily.date)
    )).scalars().all()

    rate_map = {str(r.date): float(r.error_rate) for r in rows}

    days = []
    cur = start
    while cur < end:
        days.append({"date": str(cur), "rate": rate_map.get(str(cur), 0.0)})
        cur += timedelta(days=1)

    return HeatmapResponse(month=str(start)[:7], days=days)


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count()).select_from(ExceptionRecord))).scalar()

    open_count = (await db.execute(
        select(func.count()).select_from(ExceptionRecord)
        .where(ExceptionRecord.state.in_(["ANALYST_QUEUE", "SUPERVISOR_QUEUE", "REWORK", "AGENT_FAILED"]))
    )).scalar()

    analyst_q = (await db.execute(
        select(func.count()).select_from(ExceptionRecord)
        .where(ExceptionRecord.state == "ANALYST_QUEUE")
    )).scalar()

    supervisor_q = (await db.execute(
        select(func.count()).select_from(ExceptionRecord)
        .where(ExceptionRecord.state == "SUPERVISOR_QUEUE")
    )).scalar()

    today = date.today()
    approved_today = (await db.execute(
        select(func.count()).select_from(ExceptionRecord)
        .where(and_(
            ExceptionRecord.state == "APPROVED",
            func.date(ExceptionRecord.updated_at) == today,
        ))
    )).scalar()

    today_row = (await db.execute(
        select(ErrorRateDaily).where(ErrorRateDaily.date == today)
    )).scalar_one_or_none()

    return StatsResponse(
        total_exceptions=total,
        open_exceptions=open_count,
        analyst_queue=analyst_q,
        supervisor_queue=supervisor_q,
        approved_today=approved_today,
        error_rate_today=float(today_row.error_rate) if today_row else 0.0,
    )
