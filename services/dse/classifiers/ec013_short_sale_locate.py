from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=13)
def classify_short_sale_locate(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    side = (event.get("side") or "").upper()
    is_short = side in ("SELL_SHORT", "SELL_SHORT_EXEMPT") or event.get("shortSale") is True
    locate = event.get("locateReference")
    # Exemptions: bona fide market maker, registered ETF arbitrage
    if event.get("locateExempt") or event.get("mmExempt"):
        return None
    if is_short and not locate:
        return ClassifierResult(
            exception_class_id=13,
            class_name="Short Sale Locate Missing",
            rule_citation="Reg SHO Rule 203(b)",
            field="locateReference",
            expected="LOCATE_REFERENCE_ID",
            actual="NULL",
            severity="CRITICAL",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    return None
