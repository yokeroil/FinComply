"""Tool handler implementations."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from shared.models import ExceptionRecord, Playbook, SecurityMaster, RAGDocument

# Mock OMS data
MOCK_OMS: dict[str, dict] = {
    "EVT-001": {"symbol": "AAPL", "side": "BUY", "quantity": 100, "price": 185.50, "timeInForce": "DAY", "capacity": "AGENCY", "accountType": "CUSTOMER", "exchangeMic": "XNYS"},
    "EVT-002": {"symbol": "MSFT", "side": "SELL", "quantity": 500, "price": 420.00, "timeInForce": "DAY", "capacity": "AGENCY", "accountType": "CUSTOMER", "exchangeMic": "XNAS"},
    "EVT-003": {"symbol": "NVDA", "side": "BUY", "quantity": 200, "price": 136.25, "timeInForce": "DAY", "capacity": "AGENCY", "accountType": "CUSTOMER", "exchangeMic": "XNAS", "nbboAsk": 136.30, "nbboBid": 136.20},
    "EVT-004": {"symbol": "TSLA", "side": "BUY", "quantity": 1000, "price": 175.20, "timeInForce": "DAY", "capacity": "AGENCY", "accountType": "CUSTOMER"},
    "EVT-005": {"symbol": "GOOG", "side": "SELL", "quantity": 50, "price": 175.80, "timeInForce": "DAY"},
    "EVT-006": {"symbol": "AMZN", "side": "BUY", "quantity": 75, "price": 225.10},
    "EVT-007": {"symbol": "JPM", "side": "BUY", "quantity": 300, "price": 235.00, "accountType": "CUSTOMER"},
    "EVT-008": {"symbol": "XOM", "side": "SELL", "quantity": 400, "price": 115.30, "capacity": "AGENCY"},
    "EVT-009": {"symbol": "WMT", "side": "BUY", "quantity": 200, "price": 85.40, "exchangeMic": "XNYS"},
    "EVT-013": {"symbol": "TSLA", "side": "SELL_SHORT", "quantity": 500, "price": 174.50, "shortSale": True},
    "EVT-014": {"symbol": "AAPL", "side": "BUY", "quantity": 2500000, "price": 185.50, "largeTraderID": "LTID-00001234"},
    "EVT-019": {"symbol": "V", "side": "BUY", "quantity": 200, "price": 320.10},
}

# Valid CAT field values
VALID_TIF = {"DAY", "IOC", "FOK", "GTD", "GTC", "GTX", "OPG", "MOC", "LOC"}
VALID_CAPACITY = {"AGENCY", "PRINCIPAL", "RISKLESS_PRINCIPAL", "MIXED"}
VALID_ACCOUNT = {"CUSTOMER", "PROPRIETARY", "MARKET_MAKER", "EMPLOYEE"}


async def handle_get_exception_details(inputs: dict, db: AsyncSession) -> dict:
    exc_id = inputs.get("exception_id")
    try:
        result = await db.execute(select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exc_id)))
        exc = result.scalar_one_or_none()
        if not exc:
            return {"error": f"Exception {exc_id} not found"}
        return {
            "exception_id": str(exc.id),
            "class_id": exc.exception_class_id,
            "class_name": exc.class_name,
            "rule_citation": exc.rule_citation,
            "severity": exc.severity,
            "state": exc.state,
            "authorization_tier": exc.authorization_tier,
            "event_id": exc.event_id,
            "symbol": exc.symbol,
            "field_name": exc.field_name,
            "expected_value": exc.expected_value,
            "actual_value": exc.actual_value,
            "raw_event": exc.raw_event,
        }
    except Exception as e:
        return {"error": str(e)}


async def handle_get_playbook(inputs: dict, db: AsyncSession) -> dict:
    class_id = inputs.get("exception_class_id")
    try:
        result = await db.execute(select(Playbook).where(Playbook.exception_class_id == class_id))
        pb = result.scalar_one_or_none()
        if not pb:
            return {"error": f"No playbook for class {class_id}"}
        return {
            "class_name": pb.class_name,
            "rule_citation": pb.rule_citation,
            "authorization_tier": pb.authorization_tier,
            "investigation_steps": pb.investigation_steps,
            "correction_template": pb.correction_template,
        }
    except Exception as e:
        return {"error": str(e)}


async def handle_get_oms_snapshot(inputs: dict, db: AsyncSession) -> dict:
    event_id = inputs.get("event_id", "")
    data = MOCK_OMS.get(event_id)
    if data:
        return {"event_id": event_id, "source": "OMS", "data": data}
    return {"event_id": event_id, "source": "OMS", "data": {}, "note": "No OMS record found — verify event_id"}


async def handle_validate_correction(inputs: dict, db: AsyncSession) -> dict:
    field = inputs.get("field", "")
    value = str(inputs.get("value", ""))
    errors = []
    if field == "timeInForce" and value not in VALID_TIF:
        errors.append(f"Invalid TIF value: {value}. Valid: {VALID_TIF}")
    if field == "capacity" and value not in VALID_CAPACITY:
        errors.append(f"Invalid capacity: {value}. Valid: {VALID_CAPACITY}")
    if field == "accountType" and value not in VALID_ACCOUNT:
        errors.append(f"Invalid accountType: {value}. Valid: {VALID_ACCOUNT}")
    if field == "quantity":
        try:
            q = int(value)
            if q <= 0:
                errors.append("Quantity must be positive")
        except ValueError:
            errors.append("Quantity must be an integer")
    if field == "price":
        try:
            p = float(value)
            if p <= 0:
                errors.append("Price must be positive")
        except ValueError:
            errors.append("Price must be a number")
    return {"valid": len(errors) == 0, "errors": errors, "field": field, "value": value}


async def handle_submit_correction_draft(inputs: dict, db: AsyncSession) -> dict:
    exc_id = inputs.get("exception_id")
    correction = inputs.get("correction", {})
    summary = inputs.get("evidence_summary", "")
    try:
        from sqlalchemy import update
        from datetime import datetime, timezone
        await db.execute(
            update(ExceptionRecord)
            .where(ExceptionRecord.id == uuid.UUID(exc_id))
            .values(proposed_correction=correction, updated_at=datetime.now(timezone.utc))
        )
        await db.flush()
        return {"status": "draft_staged", "exception_id": exc_id, "correction": correction}
    except Exception as e:
        return {"error": str(e)}


async def handle_query_rulebook_rag(inputs: dict, db: AsyncSession) -> dict:
    query = inputs.get("query", "")
    top_k = inputs.get("top_k", 3)
    try:
        # Text search fallback (no embeddings required)
        results = (await db.execute(
            select(RAGDocument)
            .where(RAGDocument.content.ilike(f"%{query[:50]}%"))
            .limit(top_k)
        )).scalars().all()
        if not results:
            # Broader search on title
            results = (await db.execute(
                select(RAGDocument).limit(top_k)
            )).scalars().all()
        return {
            "results": [
                {"title": r.title, "source": r.source, "excerpt": r.content[:500]}
                for r in results
            ]
        }
    except Exception as e:
        return {"error": str(e), "results": []}


async def handle_lookup_security_master(inputs: dict, db: AsyncSession) -> dict:
    symbol = inputs.get("symbol", "").upper()
    try:
        result = await db.execute(select(SecurityMaster).where(SecurityMaster.symbol == symbol))
        sm = result.scalar_one_or_none()
        if sm:
            return {
                "found": True,
                "symbol": sm.symbol,
                "cusip": sm.cusip,
                "exchange": sm.exchange,
                "tick_size": float(sm.tick_size) if sm.tick_size else None,
                "lot_size": sm.lot_size,
            }
        # Check for common typos
        all_symbols = (await db.execute(select(SecurityMaster.symbol))).scalars().all()
        suggestions = [s for s in all_symbols if s.startswith(symbol[:2])]
        return {"found": False, "symbol": symbol, "suggestions": suggestions[:3]}
    except Exception as e:
        return {"error": str(e)}


async def handle_get_clock_sync(inputs: dict, db: AsyncSession) -> dict:
    device_id = inputs.get("device_id", "OMS-SYSTEM-1")
    timestamp = inputs.get("timestamp", "")
    import random
    drift_ms = round(random.uniform(-30, 130), 2)
    return {
        "device_id": device_id,
        "event_timestamp": timestamp,
        "nist_reference": "time.nist.gov",
        "drift_ms": drift_ms,
        "threshold_ms": 50.0,
        "is_outlier": abs(drift_ms) > 500,
        "exceeds_t1_threshold": abs(drift_ms) > 50,
        "note": "Mock NIST data for MVP — connect to time.nist.gov for production",
    }


TOOL_HANDLERS = {
    "get_exception_details": handle_get_exception_details,
    "get_playbook": handle_get_playbook,
    "get_oms_snapshot": handle_get_oms_snapshot,
    "validate_correction": handle_validate_correction,
    "submit_correction_draft": handle_submit_correction_draft,
    "query_rulebook_rag": handle_query_rulebook_rag,
    "lookup_security_master": handle_lookup_security_master,
    "get_clock_sync": handle_get_clock_sync,
}
