from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=15)
def classify_duplicate_submission(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    event_id = event.get("event_id") or event.get("eventId")
    if not event_id:
        return None
    if ctx.submission_history.count(event_id) > 1:
        return ClassifierResult(
            exception_class_id=15,
            class_name="Duplicate Submission",
            rule_citation="FINRA Rule 6830",
            field="event_id",
            expected="UNIQUE",
            actual=f"DUPLICATE:{event_id}",
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
