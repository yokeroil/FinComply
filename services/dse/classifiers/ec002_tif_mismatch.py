from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=2)
def classify_tif_mismatch(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    submitted = event.get("timeInForce")
    oms = ctx.get_oms("timeInForce")
    if submitted and oms and submitted != oms:
        return ClassifierResult(
            exception_class_id=2,
            class_name="TIF Mismatch",
            rule_citation="FINRA Rule 6830",
            field="timeInForce",
            expected=oms,
            actual=submitted,
            severity="CRITICAL",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    return None
