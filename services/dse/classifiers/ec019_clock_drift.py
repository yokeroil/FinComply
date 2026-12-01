from .registry import classifier, ClassifierResult, ClassificationContext

DRIFT_THRESHOLD_MS = 50.0


@classifier(class_id=19)
def classify_clock_drift(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    drift_ms = ctx.clock_drift_ms or event.get("drift_ms", 0)
    try:
        drift_ms = float(drift_ms)
    except (TypeError, ValueError):
        return None
    if abs(drift_ms) > DRIFT_THRESHOLD_MS:
        return ClassifierResult(
            exception_class_id=19,
            class_name="Clock Drift Detected",
            rule_citation="FINRA Rule 6820",
            field="timestamp_drift",
            expected=f"< {DRIFT_THRESHOLD_MS}ms",
            actual=f"{drift_ms:.1f}ms",
            severity="HIGH",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    return None
