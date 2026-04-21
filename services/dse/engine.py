import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from shared.models import ExceptionRecord, SecurityMaster
from classifiers import CLASSIFIERS, ClassificationContext


# Mock OMS snapshot data keyed by event_id
MOCK_OMS_DATA: dict[str, dict] = {
    "EVT-002": {"timeInForce": "DAY", "quantity": 500, "price": 420.00, "side": "SELL", "symbol": "MSFT", "capacity": "AGENCY", "accountType": "CUSTOMER"},
    "EVT-004": {"quantity": 1000, "price": 175.20, "side": "BUY", "symbol": "TSLA", "capacity": "AGENCY", "accountType": "CUSTOMER"},
    "EVT-006": {"side": "BUY", "quantity": 75, "price": 225.10, "symbol": "AMZN"},
    "EVT-007": {"accountType": "CUSTOMER", "quantity": 300, "price": 235.00, "symbol": "JPM"},
    "EVT-008": {"capacity": "AGENCY", "quantity": 400, "price": 115.30, "symbol": "XOM"},
    "EVT-009": {"exchangeMic": "XNYS", "quantity": 200, "price": 85.40, "symbol": "WMT", "routeDestination": "XNYS"},
    "EVT-018": {"routeDestination": "XNYS", "quantity": 80, "price": 595.20, "symbol": "META"},
}

# Mock NBBO data keyed by symbol
MOCK_NBBO_DATA: dict[str, dict] = {
    "NVDA": {"bid": 136.20, "ask": 136.30},
    "AAPL": {"bid": 185.45, "ask": 185.55},
    "MSFT": {"bid": 419.90, "ask": 420.10},
    "TSLA": {"bid": 175.00, "ask": 175.40},
    "GOOG": {"bid": 175.75, "ask": 175.85},
}


async def classify_event(event: dict, db: AsyncSession) -> list[ExceptionRecord]:
    event_id = event.get("event_id") or event.get("eventId", "")
    symbol = event.get("symbol", "")

    # Build classification context
    sm_rows = (await db.execute(select(SecurityMaster.symbol))).scalars().all()
    security_master_symbols = set(sm_rows)

    oms = MOCK_OMS_DATA.get(event_id, {})
    nbbo = MOCK_NBBO_DATA.get(symbol, {})
    # Also use inline NBBO fields from event
    if not nbbo:
        nbbo = {"bid": event.get("nbboBid"), "ask": event.get("nbboAsk")}

    ctx = ClassificationContext(
        oms_snapshot=oms,
        security_master_symbols=security_master_symbols,
        nbbo_snapshot=nbbo,
        submission_history=[event_id],  # MVP: only check within same event batch
        order_lifecycle={},
        clock_drift_ms=float(event.get("drift_ms", 0)),
    )

    created = []
    for class_id, fn in sorted(CLASSIFIERS.items()):
        try:
            result = fn(event, ctx)
        except Exception:
            continue
        if result is None:
            continue

        exc = ExceptionRecord(
            exception_class_id=result.exception_class_id,
            class_name=result.class_name,
            rule_citation=result.rule_citation,
            authorization_tier=result.authorization_tier,
            severity=result.severity,
            state="INGESTED",
            event_id=event_id or str(uuid.uuid4()),
            parent_order_id=event.get("parent_order_id") or event.get("parentOrderId"),
            symbol=symbol,
            field_name=result.field,
            expected_value=result.expected,
            actual_value=result.actual,
            raw_event=event,
        )
        db.add(exc)
        created.append(exc)

    if created:
        await db.flush()

    return created
