from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=10)
def classify_option_leg_missing(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    complex_order_id = event.get("complexOrderId")
    leg_seq = event.get("legSequence")
    if not complex_order_id:
        return None
    # OMS should indicate expected number of legs
    expected_legs = ctx.get_oms("expectedLegs", 0)
    if not expected_legs or expected_legs <= 1:
        return None
    # Check how many leg events are in the submission history for this complexOrderId
    # Simplified: check if the leg sequence field shows gaps
    if leg_seq is not None:
        try:
            current_leg = int(leg_seq)
            if current_leg > expected_legs:
                return ClassifierResult(
                    exception_class_id=10,
                    class_name="Option Leg Missing",
                    rule_citation="FINRA Rule 6830",
                    field="legSequence",
                    expected=f"1 through {expected_legs}",
                    actual=f"leg {current_leg} of {expected_legs}",
                    severity="HIGH",
                    authorization_tier="PLAYBOOK_ELIGIBLE",
                )
        except (TypeError, ValueError):
            pass
    return None
