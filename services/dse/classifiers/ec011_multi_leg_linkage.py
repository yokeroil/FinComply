from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=11)
def classify_multi_leg_linkage(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    submitted_complex_id = event.get("complexOrderId")
    oms_complex_id = ctx.get_oms("complexOrderId")
    if submitted_complex_id and oms_complex_id and submitted_complex_id != oms_complex_id:
        return ClassifierResult(
            exception_class_id=11,
            class_name="Multi-Leg Linkage Broken",
            rule_citation="FINRA Rule 6830",
            field="complexOrderId",
            expected=oms_complex_id,
            actual=submitted_complex_id,
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
