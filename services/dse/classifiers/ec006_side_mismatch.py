from .registry import classifier, ClassifierResult, ClassificationContext

VALID_SIDES = {"BUY", "SELL", "SELL_SHORT", "SELL_SHORT_EXEMPT"}


@classifier(class_id=6)
def classify_side_mismatch(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    submitted = (event.get("side") or "").upper()
    oms = (ctx.get_oms("side") or "").upper()
    if submitted and oms and submitted != oms:
        return ClassifierResult(
            exception_class_id=6,
            class_name="Side Mismatch",
            rule_citation="FINRA Rule 6830",
            field="side",
            expected=oms,
            actual=submitted,
            severity="HIGH",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
