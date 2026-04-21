from .registry import classifier, ClassifierResult, ClassificationContext

LARGE_TRADER_SHARE_THRESHOLD = 2_000_000
LARGE_TRADER_VALUE_THRESHOLD = 20_000_000


@classifier(class_id=14)
def classify_large_trader_id(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    quantity = event.get("quantity", 0)
    price = event.get("price", 0)
    ltid = event.get("largeTraderID")
    try:
        quantity = int(quantity)
        price = float(price)
        notional = quantity * price
    except (TypeError, ValueError):
        return None
    if (quantity >= LARGE_TRADER_SHARE_THRESHOLD or notional >= LARGE_TRADER_VALUE_THRESHOLD) and not ltid:
        return ClassifierResult(
            exception_class_id=14,
            class_name="Large Trader ID Missing",
            rule_citation="SEC Rule 13h-1",
            field="largeTraderID",
            expected="LTID_VALUE",
            actual="NULL",
            severity="HIGH",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
