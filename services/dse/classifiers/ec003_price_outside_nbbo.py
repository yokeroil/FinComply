from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=3)
def classify_price_outside_nbbo(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    price = event.get("price")
    nbbo = ctx.nbbo_snapshot
    if price is None or not nbbo:
        return None
    bid = nbbo.get("bid") or nbbo.get("nbboBid")
    ask = nbbo.get("ask") or nbbo.get("nbboAsk")
    if bid is None or ask is None:
        bid = event.get("nbboBid")
        ask = event.get("nbboAsk")
    if bid is None or ask is None:
        return None
    try:
        price = float(price)
        bid = float(bid)
        ask = float(ask)
    except (TypeError, ValueError):
        return None
    if price > ask or price < bid:
        return ClassifierResult(
            exception_class_id=3,
            class_name="Price Outside NBBO",
            rule_citation="SEC Rule 611",
            field="price",
            expected=f"{bid:.2f}–{ask:.2f}",
            actual=f"{price:.2f}",
            severity="CRITICAL",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    return None
