from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=12)
def classify_trade_through(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    """Execution price worse than NBBO at time of execution."""
    price = event.get("price")
    side = (event.get("side") or "").upper()
    nbbo = ctx.nbbo_snapshot
    if price is None or not nbbo or not side:
        return None
    bid = nbbo.get("bid") or nbbo.get("nbboBid") or event.get("nbboBid")
    ask = nbbo.get("ask") or nbbo.get("nbboAsk") or event.get("nbboAsk")
    # Check ISO or exempt flag
    if event.get("isoIndicator") or event.get("tradeThruExempt"):
        return None
    if bid is None or ask is None:
        return None
    try:
        price = float(price)
        bid = float(bid)
        ask = float(ask)
    except (TypeError, ValueError):
        return None
    # Buy side: execution price > protected ask = trade-through
    # Sell side: execution price < protected bid = trade-through
    trade_through = False
    if side in ("BUY",) and price > ask * 1.001:  # 0.1% tolerance
        trade_through = True
    elif side in ("SELL", "SELL_SHORT") and price < bid * 0.999:
        trade_through = True
    if trade_through:
        return ClassifierResult(
            exception_class_id=12,
            class_name="Trade Through Violation",
            rule_citation="SEC Rule 611",
            field="price",
            expected=f"<= {ask:.2f} (ask)" if side == "BUY" else f">= {bid:.2f} (bid)",
            actual=f"{price:.2f}",
            severity="CRITICAL",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    return None
