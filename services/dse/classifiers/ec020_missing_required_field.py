from .registry import classifier, ClassifierResult, ClassificationContext

REQUIRED_FIELDS = [
    "event_id", "symbol", "side", "quantity", "price",
    "timeInForce", "orderType", "capacity", "exchangeMic",
    "submissionTimestamp", "executionTimestamp", "accountType",
]


@classifier(class_id=20)
def classify_missing_required_field(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    for field in REQUIRED_FIELDS:
        val = event.get(field)
        if val is None or val == "" or val == "NULL":
            return ClassifierResult(
                exception_class_id=20,
                class_name="Missing Required Field",
                rule_citation="FINRA Rule 6830",
                field=field,
                expected="NON_NULL_VALUE",
                actual="NULL",
                severity="MEDIUM",
                authorization_tier="PLAYBOOK_ELIGIBLE",
            )
    return None
