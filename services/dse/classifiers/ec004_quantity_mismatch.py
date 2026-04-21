from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=4)
def classify_quantity_mismatch(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    submitted = event.get("quantity")
    oms = ctx.get_oms("quantity")
    if submitted is None or oms is None:
        return None
    try:
        if int(submitted) != int(oms):
            return ClassifierResult(
                exception_class_id=4,
                class_name="Quantity Mismatch",
                rule_citation="FINRA Rule 6830",
                field="quantity",
                expected=str(int(oms)),
                actual=str(int(submitted)),
                severity="HIGH",
                authorization_tier="SUPERVISOR_REQUIRED",
            )
    except (TypeError, ValueError):
        pass
    return None
