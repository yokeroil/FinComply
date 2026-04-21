from datetime import datetime, timezone, timedelta
from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=1)
def classify_late_report(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    ts_str = event.get("submissionTimestamp") or event.get("submission_timestamp")
    exec_ts_str = event.get("executionTimestamp") or event.get("execution_timestamp")
    if not ts_str or not exec_ts_str:
        return None
    try:
        submission_ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        exec_ts = datetime.fromisoformat(exec_ts_str.replace("Z", "+00:00"))
    except ValueError:
        return None

    # T+1 deadline: 08:00 ET on the next business day after execution
    # For MVP: T+1 08:00 UTC (simplified, no holiday calendar)
    deadline = (exec_ts.date() + timedelta(days=1))
    deadline_dt = datetime(deadline.year, deadline.month, deadline.day, 13, 0, 0, tzinfo=timezone.utc)  # 08:00 ET = 13:00 UTC

    if submission_ts > deadline_dt:
        late_by = submission_ts - deadline_dt
        return ClassifierResult(
            exception_class_id=1,
            class_name="Late Report",
            rule_citation="FINRA Rule 6830",
            field="submissionTimestamp",
            expected=deadline_dt.isoformat(),
            actual=submission_ts.isoformat(),
            severity="HIGH",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
