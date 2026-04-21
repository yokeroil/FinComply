from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=16)
def classify_cancel_without_original(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    cancel_type = event.get("cancelType")
    if not cancel_type:
        return None
    # A cancel event must reference a prior submission
    parent_event_id = event.get("parentEventId") or event.get("parent_event_id")
    if not parent_event_id:
        return None
    if parent_event_id not in ctx.submission_history:
        return ClassifierResult(
            exception_class_id=16,
            class_name="Cancel Without Original",
            rule_citation="FINRA Rule 6830",
            field="parentEventId",
            expected=f"EXISTING:{parent_event_id}",
            actual="NOT_FOUND",
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
