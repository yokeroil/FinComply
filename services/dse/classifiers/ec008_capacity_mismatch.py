from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=8)
def classify_capacity_mismatch(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    submitted = (event.get("capacity") or "").upper()
    oms = (ctx.get_oms("capacity") or "").upper()
    if submitted and oms and submitted != oms:
        return ClassifierResult(
            exception_class_id=8,
            class_name="Capacity Mismatch",
            rule_citation="FINRA Rule 6830",
            field="capacity",
            expected=oms,
            actual=submitted,
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
