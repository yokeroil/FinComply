from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=17)
def classify_sequence_gap(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    parent_id = event.get("parentOrderId") or event.get("parent_order_id")
    seq = event.get("sequenceNumber") or event.get("sequence_number")
    if not parent_id or seq is None:
        return None
    try:
        seq = int(seq)
    except (TypeError, ValueError):
        return None
    known = sorted(ctx.order_lifecycle.get(parent_id, []))
    if not known:
        return None
    # Check for gap: e.g., known=[1,2,4] — seq 3 is missing
    expected_next = known[-1] + 1
    if seq > expected_next:
        return ClassifierResult(
            exception_class_id=17,
            class_name="Sequence Gap",
            rule_citation="FINRA Rule 6830",
            field="sequenceNumber",
            expected=str(expected_next),
            actual=str(seq),
            severity="LOW",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
